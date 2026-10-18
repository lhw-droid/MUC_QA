"""PostgreSQL 真实数据库集成测试（默认跳过）。

本套测试需要一台可用的 PostgreSQL，且**会清空数据表**，请务必指向专用测试库。

运行方式：
    $env:MUC_QA_TEST_POSTGRES_URL = "postgresql://muc_qa:password@localhost:5432/muc_qa_test"
    python -m unittest tests.test_postgres_live -v

该套件在开发机上未安装 psycopg / 无数据库时不会执行，可作为上线前的自检。
"""

from __future__ import annotations

import os
import unittest
import uuid

from app.core.config import Settings
from app.core.context import CurrentUser
from app.core.errors import AppError
from app.db.database import IntegrityError, open_database
from app.db.migrations import apply_migrations
from app.repositories import questions as questions_repo
from app.repositories import users as users_repo
from app.schemas.answer import AnswerCreateRequest
from app.schemas.auth import LoginRequest, RegisterRequest
from app.schemas.question import QuestionCreateRequest
from app.services import answer_service, auth_service, question_service, search_service

POSTGRES_URL = os.environ.get("MUC_QA_TEST_POSTGRES_URL", "").strip()
PASSWORD = "PgTest12345"


def unique(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


@unittest.skipUnless(POSTGRES_URL, "未设置 MUC_QA_TEST_POSTGRES_URL，跳过 PostgreSQL 集成测试")
class PostgresIntegrationTests(unittest.TestCase):
    settings = Settings(
        environment="test",
        debug=False,
        secret_key="postgres-integration-tests-only",
        access_token_expire_minutes=60,
        database_url=POSTGRES_URL,
        cors_origins=["http://localhost:5173"],
        cors_origin_regex=None,
        default_page_size=20,
        max_page_size=100,
    )

    @classmethod
    def setUpClass(cls) -> None:
        cls.database = open_database(POSTGRES_URL)
        apply_migrations(cls.database)
        with cls.database.session() as session:
            session.execute(
                "TRUNCATE question_tags, question_likes, answer_likes, favorites, "
                "answers, questions, tags, users RESTART IDENTITY CASCADE"
            )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.database.close()

    # ------------------------------------------------------------ 工具
    def session(self):
        return self.database.session()

    def new_user(self, prefix: str = "pg") -> tuple[dict, CurrentUser]:
        username = unique(prefix)
        email = f"{username}@example.com"
        with self.session() as session:
            response = auth_service.register(
                session,
                RegisterRequest(username=username, email=email, password=PASSWORD),
                self.settings,
            )
        viewer = CurrentUser(
            id=int(response.user.id),
            username=username,
            role=response.user.role,
            is_active=True,
        )
        return (
            {
                "id": int(response.user.id),
                "username": username,
                "email": email,
                "password": PASSWORD,
                "token": response.access_token,
            },
            viewer,
        )

    def create_question(self, viewer: CurrentUser, **overrides) -> object:
        payload = {
            "title": "PostgreSQL 集成测试问题标题",
            "content": "这是 PostgreSQL 集成测试写入的正文，长度足够通过校验。",
            "category_slug": "course-study",
            "tags": [],
        }
        payload.update(overrides)
        with self.session() as session:
            return question_service.create(session, viewer, QuestionCreateRequest(**payload))

    # ------------------------------------------------------------ 用例
    def test_migrations_seed_categories(self) -> None:
        with self.session() as session:
            total = session.query_value("SELECT COUNT(*) FROM categories")
        self.assertEqual(int(total), 9)

    def test_register_and_login(self) -> None:
        user, _ = self.new_user("pgreg")
        with self.session() as session:
            response = auth_service.login(
                session,
                LoginRequest(identifier=user["username"], password=PASSWORD),
                self.settings,
            )
        self.assertTrue(response.access_token)
        self.assertEqual(int(response.user.id), user["id"])

    def test_duplicate_username_is_case_insensitive(self) -> None:
        user, _ = self.new_user("pgdup")
        with self.session() as session:
            with self.assertRaises(AppError) as ctx:
                auth_service.register(
                    session,
                    RegisterRequest(
                        username=user["username"].upper(),
                        email=f"{unique('other')}@example.com",
                        password=PASSWORD,
                    ),
                    self.settings,
                )
        self.assertEqual(ctx.exception.status_code, 409)

    def test_raw_integrity_error_is_normalised(self) -> None:
        user, _ = self.new_user("pgraise")
        with self.session() as session:
            with self.assertRaises(IntegrityError):
                session.insert(
                    "INSERT INTO users (username, email, password_hash, nickname, role, "
                    "is_active, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
                    (user["username"], user["email"], "x", "x", "student", "now", "now"),
                )

    def test_case_insensitive_lookup(self) -> None:
        user, _ = self.new_user("pgcase")
        with self.session() as session:
            found = users_repo.get_by_username(session, user["username"].upper())
        self.assertIsNotNone(found)
        self.assertEqual(int(found["id"]), user["id"])

    def test_question_tag_filter_and_pagination(self) -> None:
        _, author = self.new_user("pgauthor")
        tag = unique("tag")
        ids = [self.create_question(author, tags=[tag]).id for _ in range(3)]
        with self.session() as session:
            page = question_service.list_questions(
                session, tag=tag, page=1, page_size=2, sort="newest"
            )
        self.assertEqual(page.total, 3)
        self.assertEqual(len(page.items), 2)
        self.assertTrue(page.has_next)
        self.assertEqual({item.id for item in page.items} <= set(ids), True)

    def test_accept_answer_sets_solved(self) -> None:
        _, author = self.new_user("pgaccept")
        _, helper = self.new_user("pghelper")
        question = self.create_question(author, tags=[unique("acc")])
        with self.session() as session:
            answer = answer_service.create(
                session, helper, question.id, AnswerCreateRequest(content="PostgreSQL 下的回答内容。")
            )
        with self.session() as session:
            detail = question_service.accept_answer(session, author, question.id, answer.id)
        self.assertEqual(detail.accepted_answer_id, answer.id)
        self.assertTrue(detail.is_solved)
        with self.session() as session:
            row = session.query_one("SELECT is_accepted FROM answers WHERE id = ?", (answer.id,))
        self.assertEqual(int(row["is_accepted"]), 1)

    def test_like_and_favorite_are_idempotent(self) -> None:
        _, author = self.new_user("pgowner")
        _, helper = self.new_user("pgliker")
        question = self.create_question(author, tags=[unique("like")])
        with self.session() as session:
            first = question_service.like(session, helper, question.id)
        with self.session() as session:
            second = question_service.like(session, helper, question.id)
        self.assertEqual(int(first.likes_count), 1)
        self.assertEqual(int(second.likes_count), 1)
        with self.session() as session:
            question_service.favorite(session, helper, question.id)
        with self.session() as session:
            state = question_service.favorite(session, helper, question.id)
        self.assertEqual(int(state.favorites_count), 1)

    def test_search_finds_question(self) -> None:
        _, author = self.new_user("pgsearch")
        token = unique("kw")
        self.create_question(author, title=f"宿舍热水供应时间 {token}", tags=[unique("s")])
        with self.session() as session:
            result = search_service.search(session, keyword=token)
        self.assertGreaterEqual(int(result.questions.total), 1)

    def test_delete_question_cascades_answers(self) -> None:
        _, author = self.new_user("pgdel")
        _, helper = self.new_user("pgdelans")
        question = self.create_question(author, tags=[unique("del")])
        with self.session() as session:
            answer_service.create(
                session, helper, question.id, AnswerCreateRequest(content="待级联删除的回答。")
            )
        with self.session() as session:
            question_service.delete(session, author, question.id)
        with self.session() as session:
            left = session.query_value(
                "SELECT COUNT(*) FROM answers WHERE question_id = ?", (question.id,)
            )
            views = questions_repo.get_by_id(session, question.id)
        self.assertEqual(int(left), 0)
        self.assertIsNone(views)


if __name__ == "__main__":
    unittest.main()