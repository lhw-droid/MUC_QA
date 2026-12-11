"""服务层 / 仓储层集成测试：注册登录、问题、回答、互动、搜索。

这些用例真实读写 SQLite 文件、真实执行迁移与业务规则，但不依赖事件循环
与网络，因此在任何环境（含禁止本机 socket 的受限沙箱）都能运行。
"""

from __future__ import annotations

import unittest
from typing import Any

from pydantic import ValidationError

from app.core.errors import AppError
from app.core.tokens import decode_access_token
from app.db.migrations import LATEST_VERSION, MIGRATIONS, apply_migrations
from app.repositories import answers as answers_repo
from app.repositories import categories as categories_repo
from app.repositories import favorites as favorites_repo
from app.repositories import questions as questions_repo
from app.repositories import users as users_repo
from app.schemas.answer import AnswerCreateRequest, AnswerUpdateRequest
from app.schemas.auth import LoginRequest, PasswordChangeRequest, RegisterRequest
from app.schemas.question import QuestionCreateRequest, QuestionUpdateRequest
from app.schemas.user import UserUpdateRequest
from app.services import (
    answer_service,
    auth_service,
    favorite_service,
    question_service,
    search_service,
)
from tests.support import TEST_PASSWORD, CoreTestCase


class QuestionHelperMixin:
    """构造测试数据的公共方法。"""

    def create_question(self, viewer: Any, **overrides: Any) -> Any:
        payload: dict[str, Any] = {
            "title": "自动化测试问题标题",
            "content": "这是自动化测试写入的问题正文，长度足够通过校验。",
            "category_slug": "course-study",
            "tags": [],
        }
        payload.update(overrides)
        with self.session() as session:
            return question_service.create(session, viewer, QuestionCreateRequest(**payload))

    def create_answer(self, viewer: Any, question_id: int, content: str = "自动化测试写入的回答内容。") -> Any:
        with self.session() as session:
            return answer_service.create(
                session, viewer, question_id, AnswerCreateRequest(content=content)
            )


# ============================================================== 迁移与结构
class MigrationTests(QuestionHelperMixin, CoreTestCase):
    def test_migrations_recorded_and_idempotent(self) -> None:
        with self.session() as session:
            versions = [
                int(row["version"])
                for row in session.query_all("SELECT version FROM schema_migrations ORDER BY version")
            ]
        self.assertEqual(versions, [migration.version for migration in MIGRATIONS])
        self.assertEqual(versions[-1], LATEST_VERSION)
        self.assertEqual(apply_migrations(self.database), [], "重复执行迁移不应再次应用")

    def test_expected_tables_exist(self) -> None:
        with self.session() as session:
            rows = session.query_all("SELECT name FROM sqlite_master WHERE type = 'table'")
        names = {row["name"] for row in rows}
        expected = {
            "users",
            "categories",
            "questions",
            "answers",
            "tags",
            "question_tags",
            "question_likes",
            "answer_likes",
            "favorites",
            "schema_migrations",
        }
        self.assertTrue(expected.issubset(names), f"缺少表：{expected - names}")

    def test_wal_and_foreign_keys_enabled(self) -> None:
        with self.session() as session:
            journal_mode = str(session.query_value("PRAGMA journal_mode", default="")).lower()
            foreign_keys = int(session.query_value("PRAGMA foreign_keys", default=0) or 0)
        self.assertEqual(journal_mode, "wal")
        self.assertEqual(foreign_keys, 1)

    def test_default_categories_seeded(self) -> None:
        with self.session() as session:
            categories = categories_repo.list_all(session)
        slugs = {row["slug"] for row in categories}
        self.assertEqual(len(categories), 9)
        self.assertIn("course-study", slugs)
        self.assertIn("course-selection", slugs)
        self.assertTrue(all(isinstance(row["questions_count"], int) for row in categories))

    def test_cascade_delete_removes_dependent_rows(self) -> None:
        _, viewer, _ = self.new_user("cascade")
        question = self.create_question(viewer)
        answer = self.create_answer(viewer, question.id)
        with self.session() as session:
            questions_repo.like(session, question.id, viewer.id)
            favorites_repo.add(session, viewer.id, "question", question.id)

        with self.session() as session:
            session.execute("DELETE FROM users WHERE id = ?", (viewer.id,))

        self.assertEqual(self.count("questions", "author_id = ?", (viewer.id,)), 0)
        self.assertEqual(self.count("answers", "id = ?", (answer.id,)), 0)
        self.assertEqual(self.count("question_likes", "question_id = ?", (question.id,)), 0)
        self.assertEqual(self.count("favorites", "user_id = ?", (viewer.id,)), 0)
        self.assertEqual(self.count("question_tags", "question_id = ?", (question.id,)), 0)


# ============================================================== 认证
class AuthServiceTests(CoreTestCase):
    def test_register_creates_user_with_secure_hash(self) -> None:
        info, viewer, token = self.new_user("authreg")
        row = self.reload_user(viewer.id)
        assert row is not None
        self.assertEqual(row["username"], info["username"])
        with self.session() as session:
            password_hash = users_repo.get_password_hash(session, viewer.id)
        assert password_hash is not None
        self.assertTrue(password_hash.startswith("scrypt$"))
        self.assertNotIn(TEST_PASSWORD, password_hash)
        self.assertEqual(row["role"], "student")
        self.assertEqual(int(row["is_active"]), 1)

        payload = decode_access_token(token, self.settings.secret_key)
        self.assertEqual(payload["sub"], str(viewer.id))
        self.assertEqual(payload["username"], info["username"])

    def test_register_rejects_duplicates(self) -> None:
        info, _, _ = self.new_user("dup")
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                auth_service.register(
                    session,
                    RegisterRequest(
                        username=info["username"], email="another@example.com", password=TEST_PASSWORD
                    ),
                    self.settings,
                )
            self.assertEqual(ctx.exception.status_code, 409)
            self.assertEqual(ctx.exception.code, "conflict")

        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                auth_service.register(
                    session,
                    RegisterRequest(
                        username=f"other_{info['username']}",
                        email=info["email"],
                        password=TEST_PASSWORD,
                    ),
                    self.settings,
                )
            self.assertEqual(ctx.exception.status_code, 409)

    def test_username_and_email_lookup_is_case_insensitive(self) -> None:
        info, _, _ = self.new_user("caseins")
        with self.session() as session:
            self.assertTrue(users_repo.username_exists(session, info["username"].upper()))
            self.assertTrue(users_repo.email_exists(session, info["email"].upper()))

    def test_register_request_validation(self) -> None:
        invalid = [
            {"username": "ab", "email": "a@b.com", "password": TEST_PASSWORD},
            {"username": "has space", "email": "a@b.com", "password": TEST_PASSWORD},
            {"username": "goodname", "email": "bad-email", "password": TEST_PASSWORD},
            {"username": "goodname", "email": "a@b.com", "password": "short1"},
            {"username": "goodname", "email": "a@b.com", "password": "onlyletters"},
            {"username": "me", "email": "a@b.com", "password": TEST_PASSWORD},
            {"username": "x" * 21, "email": "a@b.com", "password": TEST_PASSWORD},
        ]
        for payload in invalid:
            with self.subTest(payload=payload):
                with self.assertRaises(ValidationError):
                    RegisterRequest(**payload)

    def test_login_success_and_failure_paths(self) -> None:
        info, viewer, _ = self.new_user("authlogin")

        with self.session() as session:
            by_username = auth_service.login(
                session, LoginRequest(identifier=info["username"], password=TEST_PASSWORD), self.settings
            )
        self.assertEqual(int(by_username.user.id), viewer.id)

        with self.session() as session:
            by_email = auth_service.login(
                session, LoginRequest(email=info["email"], password=TEST_PASSWORD), self.settings
            )
        self.assertEqual(int(by_email.user.id), viewer.id)

        with self.session() as session:
            with self.assertRaises(AppError) as wrong_ctx:
                auth_service.login(
                    session,
                    LoginRequest(identifier=info["username"], password="Wrong12345"),
                    self.settings,
                )
        self.assertEqual(wrong_ctx.exception.status_code, 401)
        self.assertEqual(wrong_ctx.exception.code, "unauthorized")

        with self.session() as session:
            with self.assertRaises(AppError) as unknown_ctx:
                auth_service.login(
                    session,
                    LoginRequest(identifier="no_such_user_1234", password=TEST_PASSWORD),
                    self.settings,
                )
        self.assertEqual(unknown_ctx.exception.status_code, 401)
        self.assertEqual(
            unknown_ctx.exception.message,
            wrong_ctx.exception.message,
            "密码错误与账号不存在的提示必须一致，避免账号枚举",
        )

    def test_login_request_requires_identifier(self) -> None:
        with self.assertRaises(ValidationError):
            LoginRequest(password=TEST_PASSWORD)
        self.assertEqual(
            LoginRequest(email="a@b.com", password=TEST_PASSWORD).login_identifier, "a@b.com"
        )

    def test_load_current_user_and_profile_update(self) -> None:
        _, viewer, _ = self.new_user("authprofile")
        with self.session() as session:
            loaded = auth_service.load_current_user(session, viewer.id)
        assert loaded is not None
        self.assertEqual(loaded.username, viewer.username)
        self.assertTrue(loaded.is_active)
        self.assertFalse(loaded.is_admin)

        with self.session() as session:
            updated = auth_service.update_me(
                session,
                viewer.id,
                UserUpdateRequest(nickname="新昵称", bio="新简介").model_dump(exclude_unset=True),
            )
        self.assertEqual(updated.nickname, "新昵称")
        self.assertEqual(updated.bio, "新简介")

        with self.session() as session:
            self.assertIsNone(auth_service.load_current_user(session, 99999999))

    def test_user_update_request_validation(self) -> None:
        with self.assertRaises(ValidationError):
            UserUpdateRequest(avatar_url="javascript:alert(1)")
        with self.assertRaises(ValidationError):
            UserUpdateRequest(nickname="x")
        self.assertIsNone(UserUpdateRequest(bio="   ").bio)

    def test_change_password(self) -> None:
        info, viewer, _ = self.new_user("authpwd")
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                auth_service.change_password(
                    session,
                    viewer.id,
                    PasswordChangeRequest(old_password="WrongOld123", new_password="BrandNew12345"),
                )
            self.assertEqual(ctx.exception.status_code, 400)
            self.assertEqual(ctx.exception.code, "invalid_password")

        with self.session() as session:
            auth_service.change_password(
                session,
                viewer.id,
                PasswordChangeRequest(old_password=TEST_PASSWORD, new_password="BrandNew12345"),
            )

        with self.session() as session:
            with self.assertRaises(AppError):
                auth_service.login(
                    session, LoginRequest(identifier=info["username"], password=TEST_PASSWORD), self.settings
                )
            auth_service.login(
                session,
                LoginRequest(identifier=info["username"], password="BrandNew12345"),
                self.settings,
            )

    def test_password_change_request_validation(self) -> None:
        with self.assertRaises(ValidationError):
            PasswordChangeRequest(old_password=TEST_PASSWORD, new_password=TEST_PASSWORD)
        with self.assertRaises(ValidationError):
            PasswordChangeRequest(old_password=TEST_PASSWORD, new_password="weak")

    def test_admin_role_flag(self) -> None:
        from app.core.context import CurrentUser

        self.assertTrue(CurrentUser(id=1, username="admin", role="admin").is_admin)
        self.assertFalse(CurrentUser(id=2, username="stu").is_admin)


# ============================================================== 问题 CRUD
class QuestionCrudTests(QuestionHelperMixin, CoreTestCase):
    def test_create_with_category_slug_and_normalized_tags(self) -> None:
        _, viewer, _ = self.new_user("qcreate")
        with self.session() as session:
            detail = question_service.create(
                session,
                viewer,
                QuestionCreateRequest(
                    title="专业选修课应该怎么选？",
                    content="希望了解选课时应该注意哪些方面。",
                    category_slug="course-selection",
                    tags=["选课", " 绩点 ", "绩点"],
                ),
            )
        self.assertEqual(detail.category.slug, "course-selection")
        self.assertEqual(sorted(detail.tags), sorted(["选课", "绩点"]))
        self.assertEqual(detail.views_count, 0)
        self.assertEqual(detail.answers_count, 0)
        self.assertFalse(detail.is_solved)
        self.assertIsNone(detail.accepted_answer_id)
        self.assertEqual(detail.author.id, viewer.id)

        with self.session() as session:
            tags = questions_repo.tags_for(session, detail.id)
        self.assertEqual(len(tags), 2, "重复标签应被去重")

    def test_create_with_category_id(self) -> None:
        _, viewer, _ = self.new_user("qcatid")
        with self.session() as session:
            category = categories_repo.get_by_slug(session, "exam-prep")
        assert category is not None
        detail = self.create_question(viewer, category_id=int(category["id"]), category_slug=None)
        self.assertEqual(detail.category.slug, "exam-prep")

    def test_create_with_unknown_category_returns_404(self) -> None:
        _, viewer, _ = self.new_user("qbadcat")
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                question_service.create(
                    session,
                    viewer,
                    QuestionCreateRequest(
                        title="分类不存在的问题", content="正文内容足够长。", category_slug="not-a-category"
                    ),
                )
        self.assertEqual(ctx.exception.status_code, 404)

    def test_create_request_validation(self) -> None:
        with self.assertRaises(ValidationError):
            QuestionCreateRequest(title="短", content="正文内容足够长。")
        with self.assertRaises(ValidationError):
            QuestionCreateRequest(title="标题足够长了", content="")
        with self.assertRaises(ValidationError):
            QuestionCreateRequest(title="标题足够长了", content="正文内容。", tags=["a", "b", "c", "d", "e", "f"])

    def test_detail_counts_views_and_reports_viewer_flags(self) -> None:
        _, viewer, _ = self.new_user("qview")
        question = self.create_question(viewer)

        with self.session() as session:
            first = question_service.get_detail(session, question.id, viewer)
        self.assertEqual(first.views_count, 1)
        self.assertFalse(first.is_liked)
        self.assertFalse(first.is_favorited)

        with self.session() as session:
            second = question_service.get_detail(session, question.id, viewer)
        self.assertEqual(second.views_count, 2)

        with self.session() as session:
            anonymous = question_service.get_detail(session, question.id, None)
        self.assertIsNone(anonymous.is_liked)
        self.assertIsNone(anonymous.is_favorited)

    def test_view_dedupe_window_and_other_device(self) -> None:
        _, viewer, _ = self.new_user("qviewwindow")
        question = self.create_question(viewer)
        start = 1_700_000_000
        window = 8 * 60 * 60
        device_a = "a" * 64
        device_b = "b" * 64

        with self.session() as session:
            self.assertTrue(
                questions_repo.increment_views_once_per_device(
                    session, question.id, device_a, now_ts=start
                )
            )
            self.assertFalse(
                questions_repo.increment_views_once_per_device(
                    session, question.id, device_a, now_ts=start + window - 1
                )
            )
            self.assertTrue(
                questions_repo.increment_views_once_per_device(
                    session, question.id, device_b, now_ts=start + 1
                )
            )
            self.assertTrue(
                questions_repo.increment_views_once_per_device(
                    session, question.id, device_a, now_ts=start + window
                )
            )
            count = session.query_value(
                "SELECT views_count FROM questions WHERE id = ?",
                (question.id,),
            )

        self.assertEqual(count, 3)
    def test_detail_of_missing_question_returns_404(self) -> None:
        _, viewer, _ = self.new_user("qmissing")
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                question_service.get_detail(session, 987654321, viewer)
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertEqual(ctx.exception.code, "not_found")

    def test_update_permissions_and_fields(self) -> None:
        _, author, _ = self.new_user("qauthor")
        _, other, _ = self.new_user("qother")
        question = self.create_question(author, tags=["旧标签"])

        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                question_service.update(
                    session, other, question.id, QuestionUpdateRequest(title="别人改的标题")
                )
            self.assertEqual(ctx.exception.status_code, 403)
            self.assertEqual(ctx.exception.code, "forbidden")

        with self.session() as session:
            updated = question_service.update(
                session,
                author,
                question.id,
                QuestionUpdateRequest(
                    title="作者改后的标题", category_slug="campus-life", tags=["新标签"]
                ),
            )
        self.assertEqual(updated.title, "作者改后的标题")
        self.assertEqual(updated.category.slug, "campus-life")
        self.assertEqual(updated.tags, ["新标签"], "标签应为覆盖式更新")

    def test_delete_permissions_and_cascade(self) -> None:
        _, author, _ = self.new_user("qdel")
        _, other, _ = self.new_user("qdelother")
        question = self.create_question(author)
        answer = self.create_answer(other, question.id)

        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                question_service.delete(session, other, question.id)
            self.assertEqual(ctx.exception.status_code, 403)

        with self.session() as session:
            question_service.delete(session, author, question.id)

        self.assertEqual(self.count("questions", "id = ?", (question.id,)), 0)
        self.assertEqual(self.count("answers", "id = ?", (answer.id,)), 0)
        with self.session() as session:
            with self.assertRaises(AppError):
                question_service.get_detail(session, question.id, author)

    def test_admin_can_modify_others_question(self) -> None:
        from app.core.context import CurrentUser

        _, author, _ = self.new_user("qadminowner")
        question = self.create_question(author)
        admin_viewer = CurrentUser(id=author.id + 500000, username="site_admin", role="admin")
        with self.session() as session:
            updated = question_service.update(
                session, admin_viewer, question.id, QuestionUpdateRequest(title="管理员修改的标题")
            )
        self.assertEqual(updated.title, "管理员修改的标题")

    def test_solve_toggle_permissions(self) -> None:
        _, author, _ = self.new_user("qsolve")
        _, other, _ = self.new_user("qsolveother")
        question = self.create_question(author)

        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                question_service.set_solved(session, other, question.id, True)
            self.assertEqual(ctx.exception.status_code, 403)

        with self.session() as session:
            solved = question_service.set_solved(session, author, question.id, True)
        self.assertTrue(solved.is_solved)

        with self.session() as session:
            reopened = question_service.set_solved(session, author, question.id, False)
        self.assertFalse(reopened.is_solved)


# ============================================================== 回答
class AnswerServiceTests(QuestionHelperMixin, CoreTestCase):
    def test_create_answer_updates_question_counter(self) -> None:
        _, author, _ = self.new_user("ansq")
        _, respondent, _ = self.new_user("ansr")
        question = self.create_question(author)

        answer = self.create_answer(respondent, question.id, "我的回答内容。")
        self.assertEqual(answer.question_id, question.id)
        self.assertEqual(answer.author.id, respondent.id)
        self.assertFalse(answer.is_accepted)
        self.assertEqual(answer.likes_count, 0)
        self.assertFalse(answer.is_liked)

        with self.session() as session:
            refreshed = questions_repo.get_by_id(session, question.id)
        assert refreshed is not None
        self.assertEqual(int(refreshed["answers_count"]), 1)

    def test_create_answer_on_missing_question_returns_404(self) -> None:
        _, respondent, _ = self.new_user("ansmissing")
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                answer_service.create(
                    session, respondent, 987654321, AnswerCreateRequest(content="回答内容。")
                )
        self.assertEqual(ctx.exception.status_code, 404)

    def test_answer_request_validation(self) -> None:
        with self.assertRaises(ValidationError):
            AnswerCreateRequest(content=" ")
        with self.assertRaises(ValidationError):
            AnswerCreateRequest(content="x" * 5001)
        with self.assertRaises(ValidationError):
            AnswerUpdateRequest(content="")

    def test_list_answers_with_sorting(self) -> None:
        _, author, _ = self.new_user("anslist")
        _, first, _ = self.new_user("ansfirst")
        _, second, _ = self.new_user("anssecond")
        question = self.create_question(author)
        a1 = self.create_answer(first, question.id, "第一个回答。")
        a2 = self.create_answer(second, question.id, "第二个回答。")

        with self.session() as session:
            answer_service.like(session, first, a2.id)
            answer_service.like(session, second, a2.id)

        with self.session() as session:
            oldest = answer_service.list_for_question(session, question.id, sort="oldest")
            newest = answer_service.list_for_question(session, question.id, sort="newest")
            hottest = answer_service.list_for_question(session, question.id, sort="hottest")

        self.assertEqual(oldest.total, 2)
        self.assertEqual([item.id for item in oldest.items], [a1.id, a2.id])
        self.assertEqual([item.id for item in newest.items], [a2.id, a1.id])
        self.assertEqual(hottest.items[0].id, a2.id, "最热应按点赞数排序")

        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                answer_service.list_for_question(session, question.id, sort="unknown-sort")
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertEqual(ctx.exception.code, "validation_error")

    def test_list_answers_of_missing_question_returns_404(self) -> None:
        _, viewer, _ = self.new_user("anslist404")
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                answer_service.list_for_question(session, 987654321)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_update_permissions(self) -> None:
        _, author, _ = self.new_user("ansupd")
        _, respondent, _ = self.new_user("ansupdr")
        question = self.create_question(author)
        answer = self.create_answer(respondent, question.id)

        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                answer_service.update(
                    session, author, answer.id, AnswerUpdateRequest(content="提问者改的回答。")
                )
            self.assertEqual(ctx.exception.status_code, 403)

        with self.session() as session:
            updated = answer_service.update(
                session, respondent, answer.id, AnswerUpdateRequest(content="作者修改后的回答。")
            )
        self.assertEqual(updated.content, "作者修改后的回答。")

    def test_delete_updates_counter_and_permissions(self) -> None:
        _, author, _ = self.new_user("ansdel")
        _, respondent, _ = self.new_user("ansdelr")
        question = self.create_question(author)
        answer = self.create_answer(respondent, question.id)

        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                answer_service.delete(session, author, answer.id)
            self.assertEqual(ctx.exception.status_code, 403)

        with self.session() as session:
            answer_service.delete(session, respondent, answer.id)

        with self.session() as session:
            refreshed = questions_repo.get_by_id(session, question.id)
        assert refreshed is not None
        self.assertEqual(int(refreshed["answers_count"]), 0)

    def test_list_by_author(self) -> None:
        _, author, _ = self.new_user("ansauthor")
        _, respondent, _ = self.new_user("ansauthorr")
        question = self.create_question(author)
        self.create_answer(respondent, question.id, "回答一。")
        self.create_answer(respondent, question.id, "回答二。")

        with self.session() as session:
            page = answer_service.list_by_author(session, respondent.id, page=1, page_size=1)
        self.assertEqual(page.total, 2)
        self.assertEqual(len(page.items), 1)
        self.assertTrue(page.has_next)


# ============================================================== 采纳 / 已解决
class AcceptAnswerTests(QuestionHelperMixin, CoreTestCase):
    def setUp(self) -> None:
        _, self.author, _ = self.new_user("acc_author")
        _, self.respondent, _ = self.new_user("acc_respondent")
        _, self.stranger, _ = self.new_user("acc_stranger")
        self.question = self.create_question(self.author)
        self.answer = self.create_answer(self.respondent, self.question.id)

    def test_non_author_cannot_accept(self) -> None:
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                question_service.accept_answer(session, self.stranger, self.question.id, self.answer.id)
        self.assertEqual(ctx.exception.status_code, 403)

    def test_cannot_accept_answer_from_another_question(self) -> None:
        other_question = self.create_question(self.author, title="另一个问题标题")
        other_answer = self.create_answer(self.respondent, other_question.id, "另一个问题的回答。")
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                question_service.accept_answer(session, self.author, self.question.id, other_answer.id)
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(ctx.exception.code, "answer_question_mismatch")

    def test_accepting_missing_answer_returns_404(self) -> None:
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                question_service.accept_answer(session, self.author, self.question.id, 987654321)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_accept_flow_marks_solved_and_switches_answer(self) -> None:
        second_answer = self.create_answer(self.stranger, self.question.id, "第二位同学的回答。")

        with self.session() as session:
            accepted = question_service.accept_answer(session, self.author, self.question.id, self.answer.id)
        self.assertTrue(accepted.is_solved)
        self.assertEqual(accepted.accepted_answer_id, self.answer.id)

        with self.session() as session:
            first_row = answers_repo.get_by_id(session, self.answer.id)
        assert first_row is not None
        self.assertEqual(int(first_row["is_accepted"]), 1)

        with self.session() as session:
            switched = question_service.accept_answer(
                session, self.author, self.question.id, second_answer.id
            )
        self.assertEqual(switched.accepted_answer_id, second_answer.id)

        with self.session() as session:
            first_row = answers_repo.get_by_id(session, self.answer.id)
            second_row = answers_repo.get_by_id(session, second_answer.id)
        assert first_row is not None and second_row is not None
        self.assertEqual(int(first_row["is_accepted"]), 0, "同一问题只能有一个采纳回答")
        self.assertEqual(int(second_row["is_accepted"]), 1)

        with self.session() as session:
            cancelled = question_service.cancel_accept(session, self.author, self.question.id)
        self.assertIsNone(cancelled.accepted_answer_id)
        self.assertFalse(cancelled.is_solved)

        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                question_service.cancel_accept(session, self.author, self.question.id)
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(ctx.exception.code, "no_accepted_answer")

    def test_deleting_accepted_answer_clears_reference(self) -> None:
        with self.session() as session:
            question_service.accept_answer(session, self.author, self.question.id, self.answer.id)

        with self.session() as session:
            answer_service.delete(session, self.respondent, self.answer.id)

        with self.session() as session:
            row = questions_repo.get_by_id(session, self.question.id)
        assert row is not None
        self.assertIsNone(row["accepted_answer_id"])
        self.assertEqual(int(row["is_solved"]), 1, "采纳被删除后仍保留提问者标记的已解决状态")

# ============================================================== 列表 / 搜索 / 排序 / 分页
class QuestionListTests(QuestionHelperMixin, CoreTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.tag = f"lt{cls.unique('x')[:6]}"
        cls.keyword = f"kw{cls.unique('k')[:6]}"

    def setUp(self) -> None:
        # 每个测试方法使用独立数据集，避免相互影响
        _, self.author, _ = self.new_user("listauthor")
        _, self.helper, _ = self.new_user("listhelper")
        self.tag = f"{self.tag}{self.unique('t')[2:]}"

        self.q_oldest = self.create_question(
            self.author, title=f"A 最早发布的问题 {self.keyword}", tags=[self.tag]
        )
        self.q_hot = self.create_question(
            self.author, title="B 有回答和点赞的问题", category_slug="exam-prep", tags=[self.tag]
        )
        self.q_newest = self.create_question(
            self.author, title="C 最新发布的问题", category_slug="career", tags=[self.tag]
        )

        self.create_answer(self.helper, self.q_hot.id, "第一条回答。")
        self.create_answer(self.helper, self.q_hot.id, "第二条回答。")
        with self.session() as session:
            question_service.like(session, self.helper, self.q_hot.id)
        with self.session() as session:
            question_service.set_solved(session, self.author, self.q_newest.id, True)

        # 让三个问题在浏览量上出现明确差异，便于验证 most_views 排序
        with self.session() as session:
            questions_repo.increment_views(session, self.q_oldest.id, amount=5)

    def list_ids(self, **kwargs) -> list[int]:
        kwargs.setdefault("tag", self.tag)
        with self.session() as session:
            page = question_service.list_questions(session, **kwargs)
        return [item.id for item in page.items]

    def test_filter_by_tag_isolates_data(self) -> None:
        with self.session() as session:
            page = question_service.list_questions(session, tag=self.tag, page_size=100)
        self.assertEqual(page.total, 3)
        self.assertTrue(all(item.tags == [self.tag] for item in page.items))

    def test_sort_options(self) -> None:
        self.assertEqual(self.list_ids(sort="newest")[0], self.q_newest.id)
        self.assertEqual(self.list_ids(sort="oldest")[0], self.q_oldest.id)
        self.assertEqual(self.list_ids(sort="hottest")[0], self.q_hot.id)
        self.assertEqual(self.list_ids(sort="most_answers")[0], self.q_hot.id)
        self.assertEqual(self.list_ids(sort="most_likes")[0], self.q_hot.id)
        self.assertEqual(self.list_ids(sort="most_views")[0], self.q_oldest.id)

    def test_invalid_sort_returns_validation_error(self) -> None:
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                question_service.list_questions(session, tag=self.tag, sort="; DROP TABLE questions")
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertEqual(ctx.exception.code, "validation_error")

    def test_keyword_search_matches_title(self) -> None:
        ids = self.list_ids(keyword=self.keyword)
        self.assertEqual(ids, [self.q_oldest.id])

    def test_keyword_search_matches_content(self) -> None:
        unique_body = self.unique("正文关键词")
        question = self.create_question(self.author, content=f"正文中包含 {unique_body} 这样的词。", tags=[self.tag])
        ids = self.list_ids(keyword=unique_body)
        self.assertEqual(ids, [question.id])

    def test_keyword_wildcards_are_escaped(self) -> None:
        # % 与 _ 必须被当作普通字符，而不是 LIKE 通配符
        tag = f"wild{self.unique('w')[:6]}"
        percent_question = self.create_question(
            self.author, title="通过率 100% 的解析说明", tags=[tag]
        )
        underscore_question = self.create_question(
            self.author, title="命名规范 a_b 示例说明", tags=[tag]
        )
        plain_question = self.create_question(self.author, title="普通标题无需转义", tags=[tag])

        self.assertEqual(
            self.list_ids(tag=tag, keyword="%"),
            [percent_question.id],
            "% 应视为普通字符，不应匹配任意字符串",
        )
        self.assertEqual(
            self.list_ids(tag=tag, keyword="_"),
            [underscore_question.id],
            "_ 应视为普通字符，不应匹配任意单个字符",
        )
        self.assertEqual(
            set(self.list_ids(tag=tag, page_size=100)),
            {percent_question.id, underscore_question.id, plain_question.id},
        )

    def test_filter_by_category_and_author(self) -> None:
        with self.session() as session:
            category = categories_repo.get_by_slug(session, "exam-prep")
        assert category is not None
        self.assertEqual(
            self.list_ids(category="exam-prep"), [self.q_hot.id], "按分类 slug 过滤"
        )
        self.assertEqual(
            self.list_ids(category_id=int(category["id"])), [self.q_hot.id], "按分类 ID 过滤"
        )
        self.assertEqual(
            self.list_ids(author_id=self.author.id, sort="oldest", page_size=100),
            [self.q_oldest.id, self.q_hot.id, self.q_newest.id],
            "按作者筛选应只返回该作者的问题",
        )

    def test_filter_by_solved_and_unanswered(self) -> None:
        self.assertEqual(self.list_ids(is_solved=True), [self.q_newest.id])
        unanswered = self.list_ids(only_unanswered=True)
        self.assertIn(self.q_oldest.id, unanswered)
        self.assertNotIn(self.q_hot.id, unanswered)

    def test_pagination(self) -> None:
        first = self.list_ids(sort="newest", page=1, page_size=2)
        with self.session() as session:
            page = question_service.list_questions(session, tag=self.tag, page=1, page_size=2, sort="newest")
        self.assertEqual(page.total, 3)
        self.assertEqual(page.pages, 2)
        self.assertEqual(len(first), 2)
        self.assertFalse(page.has_prev)
        self.assertTrue(page.has_next)

        with self.session() as session:
            last = question_service.list_questions(session, tag=self.tag, page=2, page_size=2, sort="newest")
        self.assertEqual(len(last.items), 1)
        self.assertTrue(last.has_prev)
        self.assertFalse(last.has_next)

        with self.session() as session:
            beyond = question_service.list_questions(session, tag=self.tag, page=99, page_size=2)
        self.assertEqual(beyond.items, [])
        self.assertEqual(beyond.total, 3)

    def test_categories_counts_reflect_questions(self) -> None:
        with self.session() as session:
            category = categories_repo.get_by_slug(session, "career")
        assert category is not None
        self.assertGreaterEqual(int(category["questions_count"]), 1)


class SearchServiceTests(CoreTestCase):
    def setUp(self) -> None:
        _, self.viewer, _ = self.new_user("searchuser")
        self.token = self.unique("搜索关键词")
        with self.session() as session:
            self.question = question_service.create(
                session,
                self.viewer,
                QuestionCreateRequest(
                    title=f"关于 {self.token} 的问题",
                    content=f"正文里也出现了 {self.token} 这个词。",
                    category_slug="course-study",
                ),
            )
        with self.session() as session:
            self.answer = answer_service.create(
                session,
                self.viewer,
                self.question.id,
                AnswerCreateRequest(content=f"回答里同样包含 {self.token} 。"),
            )

    def test_search_all_returns_questions_and_answers(self) -> None:
        with self.session() as session:
            result = search_service.search(session, keyword=self.token)
        self.assertEqual(result.query, self.token)
        self.assertEqual(result.questions.total, 1)
        self.assertEqual(result.answers.total, 1)
        self.assertEqual(result.questions.items[0].id, self.question.id)
        self.assertEqual(result.answers.items[0].id, self.answer.id)

    def test_search_type_filters(self) -> None:
        with self.session() as session:
            questions_only = search_service.search(session, keyword=self.token, target_type="question")
            answers_only = search_service.search(session, keyword=self.token, target_type="answer")
        self.assertEqual(questions_only.questions.total, 1)
        self.assertEqual(questions_only.answers.total, 0)
        self.assertEqual(answers_only.questions.total, 0)
        self.assertEqual(answers_only.answers.total, 1)

    def test_search_validates_input(self) -> None:
        with self.session() as session:
            with self.assertRaises(AppError) as empty_ctx:
                search_service.search(session, keyword="   ")
            self.assertEqual(empty_ctx.exception.status_code, 422)

        with self.session() as session:
            with self.assertRaises(AppError) as type_ctx:
                search_service.search(session, keyword=self.token, target_type="users")
            self.assertEqual(type_ctx.exception.status_code, 422)

    def test_search_pagination(self) -> None:
        with self.session() as session:
            page = search_service.search(session, keyword=self.token, page=1, page_size=1)
        self.assertEqual(page.questions.total, 1)
        self.assertEqual(len(page.questions.items), 1)
        self.assertFalse(page.questions.has_next)

    def test_search_with_no_match_returns_empty(self) -> None:
        with self.session() as session:
            result = search_service.search(session, keyword=self.unique("没有结果"))
        self.assertEqual(result.questions.total, 0)
        self.assertEqual(result.answers.total, 0)


# ============================================================== 点赞与收藏
class InteractionTests(QuestionHelperMixin, CoreTestCase):
    def setUp(self) -> None:
        _, self.owner, _ = self.new_user("int_owner")
        _, self.other, _ = self.new_user("int_other")
        self.question = self.create_question(self.owner)
        self.answer = self.create_answer(self.other, self.question.id)

    def test_question_like_is_idempotent(self) -> None:
        with self.session() as session:
            first = question_service.like(session, self.other, self.question.id)
        self.assertTrue(first.liked)
        self.assertEqual(first.likes_count, 1)

        with self.session() as session:
            again = question_service.like(session, self.other, self.question.id)
        self.assertEqual(again.likes_count, 1, "重复点赞不应重复计数")

        with self.session() as session:
            other_like = question_service.like(session, self.owner, self.question.id)
        self.assertEqual(other_like.likes_count, 2)

        with self.session() as session:
            removed = question_service.unlike(session, self.other, self.question.id)
            removed_again = question_service.unlike(session, self.other, self.question.id)
        self.assertFalse(removed.liked)
        self.assertEqual(removed.likes_count, 1)
        self.assertEqual(removed_again.likes_count, 1, "重复取消点赞不应把计数减成负数")

    def test_like_requires_existing_question(self) -> None:
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                question_service.like(session, self.other, 987654321)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_answer_like_and_unlike(self) -> None:
        with self.session() as session:
            liked = answer_service.like(session, self.owner, self.answer.id)
            liked_again = answer_service.like(session, self.owner, self.answer.id)
        self.assertEqual(liked.likes_count, 1)
        self.assertEqual(liked_again.likes_count, 1)

        with self.session() as session:
            unlike = answer_service.unlike(session, self.owner, self.answer.id)
            unlike_again = answer_service.unlike(session, self.owner, self.answer.id)
        self.assertEqual(unlike.likes_count, 0)
        self.assertEqual(unlike_again.likes_count, 0)

    def test_question_favorite_toggle(self) -> None:
        with self.session() as session:
            added = question_service.favorite(session, self.other, self.question.id)
        self.assertTrue(added.favorited)
        self.assertEqual(added.favorites_count, 1)

        with self.session() as session:
            added_again = question_service.favorite(session, self.other, self.question.id)
        self.assertEqual(added_again.favorites_count, 1)

        with self.session() as session:
            detail = question_service.get_detail(session, self.question.id, self.other)
        self.assertTrue(detail.is_favorited)

        with self.session() as session:
            removed = question_service.unfavorite(session, self.other, self.question.id)
        self.assertFalse(removed.favorited)
        self.assertEqual(removed.favorites_count, 0)

        with self.session() as session:
            detail = question_service.get_detail(session, self.question.id, self.other)
        self.assertFalse(detail.is_favorited)

    def test_answer_favorite_toggle(self) -> None:
        with self.session() as session:
            added = answer_service.favorite(session, self.owner, self.answer.id)
        self.assertEqual(added.favorites_count, 1)

        with self.session() as session:
            detail = answer_service.get_detail(session, self.answer.id, None)
            favorites = favorite_service.list_mine(session, self.owner, target_type="answer")
        self.assertEqual(detail.id, self.answer.id)
        self.assertEqual(favorites.total, 1)
        self.assertEqual(favorites.items[0].target_id, self.answer.id)

        with self.session() as session:
            removed = answer_service.unfavorite(session, self.owner, self.answer.id)
        self.assertEqual(removed.favorites_count, 0)

    def test_favorites_list_mixes_questions_and_answers(self) -> None:
        with self.session() as session:
            question_service.favorite(session, self.owner, self.question.id)
            answer_service.favorite(session, self.owner, self.answer.id)
            all_items = favorite_service.list_mine(session, self.owner)
            questions_only = favorite_service.list_mine(session, self.owner, target_type="question")
            answers_only = favorite_service.list_mine(session, self.owner, target_type="answer")
            limited = favorite_service.list_mine(session, self.owner, page=1, page_size=1)

        self.assertEqual(all_items.total, 2)
        self.assertEqual(questions_only.total, 1)
        self.assertEqual(answers_only.total, 1)
        self.assertEqual(len(limited.items), 1)
        self.assertTrue(limited.has_next)

        types = {item.target_type for item in all_items.items}
        self.assertEqual(types, {"question", "answer"})
        answer_item = next(item for item in all_items.items if item.target_type == "answer")
        self.assertEqual(answer_item.question_id, self.question.id, "收藏回答时应带上所属问题")
        self.assertEqual(answer_item.title, self.question.title)

    def test_favorite_unknown_target_returns_404(self) -> None:
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                favorite_service.favorite(session, self.owner, "question", 987654321)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_favorite_invalid_type_returns_422(self) -> None:
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                favorite_service.favorite(session, self.owner, "user", self.owner.id)
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertEqual(ctx.exception.code, "validation_error")

    def test_user_stats_reflect_activity(self) -> None:
        with self.session() as session:
            question_service.favorite(session, self.other, self.question.id)
            question_service.like(session, self.other, self.question.id)
            answer_service.like(session, self.owner, self.answer.id)
            owner_stats = users_repo.stats(session, self.owner.id)
            other_stats = users_repo.stats(session, self.other.id)

        self.assertEqual(owner_stats["questions_count"], 1)
        self.assertEqual(owner_stats["answers_count"], 0)
        self.assertGreaterEqual(owner_stats["likes_received"], 1)
        self.assertEqual(other_stats["answers_count"], 1)
        self.assertEqual(other_stats["favorites_count"], 1)

    def test_question_liked_flag_for_viewer(self) -> None:
        with self.session() as session:
            before = question_service.get_detail(session, self.question.id, self.other)
        self.assertFalse(before.is_liked)

        with self.session() as session:
            question_service.like(session, self.other, self.question.id)
            after = question_service.get_detail(session, self.question.id, self.other)
            anonymous = question_service.get_detail(session, self.question.id, None)

        self.assertTrue(after.is_liked)
        self.assertIsNone(anonymous.is_liked)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
