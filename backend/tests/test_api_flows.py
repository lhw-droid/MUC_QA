"""端到端接口流程测试：真的发请求、真的走中间件 / 依赖 / 数据库。

运行方式（在 backend 目录下）：

    python -m unittest tests.test_api_flows -v

默认使用进程内 ASGI 传输（不需要网络与端口）。想验证真实 uvicorn + HTTP：

    PowerShell:  $env:MUC_QA_TEST_TRANSPORT="http"; python -m unittest tests.test_api_flows -v
    cmd:         set MUC_QA_TEST_TRANSPORT=http && python -m unittest tests.test_api_flows -v

注意：本文件需要 asyncio 事件循环，因此在禁止 loopback socket 的环境（部分沙箱）里
无法运行；那种环境下请改为运行 tests/test_api_contract.py（纯同步，不依赖 socket）。
"""

from __future__ import annotations

import unittest

from tests.fixture import DEFAULT_PASSWORD, ApiTestCase

PAGE_KEYS = {"items", "total", "page", "page_size", "pages", "has_prev", "has_next"}


class ApiTestCaseBase(ApiTestCase):
    """放置各测试类共用的断言辅助。"""

    def assert_page(self, body: dict, *, total: int, page: int = 1) -> None:
        self.assertEqual(set(body), PAGE_KEYS, f"分页结构不正确：{sorted(body)}")
        self.assertEqual(body["total"], total)
        self.assertEqual(body["page"], page)

    def assert_unauthorized(self, response) -> None:
        self.assert_status(response, 401, "未登录访问受保护接口")
        self.assert_error_code(response, "unauthorized")
        self.assertEqual(response.header("www-authenticate"), "Bearer")


# ============================================================ 公开只读接口
class PublicReadTests(ApiTestCaseBase):
    def test_categories_return_seeded_metadata(self) -> None:
        response = self.client.get("/categories")
        self.assert_status(response, 200, "分类列表")
        slugs = {item["slug"] for item in response.body}
        self.assertIn("course-study", slugs)
        self.assertIn("exam-prep", slugs)
        for item in response.body:
            self.assertIn("questions_count", item)
            self.assertIsInstance(item["questions_count"], int)

    def test_tags_endpoint_and_limit_validation(self) -> None:
        user = self.make_user("tagowner")
        tag = f"tag{self.unique('x')[:6]}"
        self.make_question(user["token"], tags=[tag])

        response = self.client.get("/tags", params={"limit": 5})
        self.assert_status(response, 200, "热门标签")
        self.assertLessEqual(len(response.body), 5)
        names = {item["name"] for item in response.body}
        self.assertIn(tag, names)
        for item in response.body:
            self.assertIn("questions_count", item)

        invalid = self.client.get("/tags", params={"limit": 0})
        self.assert_status(invalid, 422, "limit 超出范围")
        self.assert_error_code(invalid, "validation_error")

    def test_unknown_question_returns_error_envelope(self) -> None:
        response = self.client.get("/questions/987654321")
        self.assert_status(response, 404, "不存在的问题")
        self.assert_error_code(response, "not_found")
        self.assertTrue(response.body["error"]["message"])

    def test_unknown_user_returns_error_envelope(self) -> None:
        response = self.client.get("/users/987654321")
        self.assert_status(response, 404, "不存在的用户")
        self.assert_error_code(response, "not_found")

    def test_user_profile_reports_activity_stats(self) -> None:
        author = self.make_user("profileowner")
        helper = self.make_user("profilehelper")
        question = self.make_question(author["token"])
        self.make_answer(helper["token"], question["id"])
        self.client.put(f"/questions/{question['id']}/like", token=helper["token"])

        response = self.client.get(f"/users/{author['id']}")
        self.assert_status(response, 200, "用户主页")
        self.assertEqual(response.body["id"], author["id"])
        self.assertEqual(response.body["username"], author["username"])
        self.assertNotIn("email", response.body, "公开主页不应泄露邮箱")
        self.assertEqual(response.body["questions_count"], 1)
        self.assertGreaterEqual(response.body["likes_received"], 1)

    def test_user_question_and_answer_lists(self) -> None:
        author = self.make_user("topicowner")
        question = self.make_question(author["token"])
        answer = self.make_answer(author["token"], question["id"])

        questions = self.client.get(f"/users/{author['id']}/questions")
        self.assert_status(questions, 200, "用户问题列表")
        self.assert_page(questions.body, total=1)
        self.assertEqual(questions.body["items"][0]["id"], question["id"])

        answers = self.client.get(f"/users/{author['id']}/answers")
        self.assert_status(answers, 200, "用户回答列表")
        self.assertEqual(answers.body["total"], 1)
        self.assertEqual(answers.body["items"][0]["id"], answer["id"])
        self.assertEqual(answers.body["items"][0]["question_id"], question["id"])


# ============================================================ 问题增删改查
class QuestionCrudFlowTests(ApiTestCaseBase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.owner = cls.make_user("qowner")
        cls.other = cls.make_user("qother")

    def test_create_question_returns_full_detail(self) -> None:
        tag = f"t{self.unique('c')[:8]}"
        question = self.make_question(
            self.owner["token"], title=f"宿舍热水几点供应 {self.unique('t')}", tags=[tag]
        )
        self.assertEqual(question["author"]["id"], self.owner["id"])
        self.assertEqual(question["author"]["username"], self.owner["username"])
        self.assertEqual(question["category"]["slug"], "course-study")
        self.assertEqual(question["tags"], [tag])
        self.assertEqual(question["views_count"], 0)
        self.assertEqual(question["answers_count"], 0)
        self.assertEqual(question["likes_count"], 0)
        self.assertFalse(question["is_solved"])
        self.assertIsNone(question["accepted_answer_id"])
        self.assertFalse(question["is_liked"], "新建问题时，作者尚未点赞")

    def test_create_question_without_token_is_unauthorized(self) -> None:
        response = self.client.post(
            "/questions", body={"title": "未登录发帖", "content": "这段正文足够长所以能通过校验"}
        )
        self.assert_unauthorized(response)

    def test_detail_increments_views(self) -> None:
        question = self.make_question(self.owner["token"])
        first = self.client.get(f"/questions/{question['id']}")
        second = self.client.get(f"/questions/{question['id']}")
        self.assert_status(first, 200, "第一次查看")
        self.assert_status(second, 200, "第二次查看")
        self.assertEqual(first.body["views_count"], 1)
        self.assertEqual(second.body["views_count"], 2)
    def test_detail_deduplicates_views_by_device_header(self) -> None:
        question = self.make_question(self.owner["token"])
        path = f"/questions/{question['id']}"
        device_a = {"X-MUC-QA-Device-Id": "a" * 32}
        device_b = {"X-MUC-QA-Device-Id": "b" * 32}

        first = self.client.get(path, headers=device_a)
        repeat = self.client.get(path, headers=device_a)
        other = self.client.get(path, headers=device_b)

        self.assert_status(first, 200)
        self.assert_status(repeat, 200)
        self.assert_status(other, 200)
        self.assertEqual(first.body["views_count"], 1)
        self.assertEqual(repeat.body["views_count"], 1)
        self.assertEqual(other.body["views_count"], 2)
        self.assertIsNone(first.body["is_liked"])
        self.assertIsNone(first.body["is_favorited"])
    def test_detail_returns_viewer_flags_when_logged_in(self) -> None:
        question = self.make_question(self.owner["token"])
        response = self.client.get(f"/questions/{question['id']}", token=self.other["token"])
        self.assert_status(response, 200, "登录后查看详情")
        self.assertFalse(response.body["is_liked"])
        self.assertFalse(response.body["is_favorited"])

    def test_owner_can_update_question(self) -> None:
        question = self.make_question(self.owner["token"])
        new_title = f"修改后的标题 {self.unique('u')}"
        response = self.client.patch(
            f"/questions/{question['id']}",
            body={"title": new_title, "category_slug": "exam-prep"},
            token=self.owner["token"],
        )
        self.assert_status(response, 200, "作者修改问题")
        self.assertEqual(response.body["title"], new_title)
        self.assertEqual(response.body["category"]["slug"], "exam-prep")
        self.assertEqual(response.body["content"], question["content"], "未传字段保持不变")

    def test_owner_can_replace_tags(self) -> None:
        question = self.make_question(self.owner["token"], tags=["old"])
        response = self.client.patch(
            f"/questions/{question['id']}", body={"tags": ["new1", "new2"]}, token=self.owner["token"]
        )
        self.assert_status(response, 200, "替换标签")
        self.assertEqual(response.body["tags"], ["new1", "new2"])

    def test_non_owner_cannot_modify_question(self) -> None:
        question = self.make_question(self.owner["token"])
        response = self.client.patch(
            f"/questions/{question['id']}", body={"title": "越权修改标题"}, token=self.other["token"]
        )
        self.assert_status(response, 403, "他人修改问题")
        self.assert_error_code(response, "forbidden")

    def test_update_requires_login(self) -> None:
        question = self.make_question(self.owner["token"])
        response = self.client.patch(f"/questions/{question['id']}", body={"title": "未登录修改"})
        self.assert_unauthorized(response)

    def test_owner_can_delete_question_and_answers_disappear(self) -> None:
        question = self.make_question(self.owner["token"])
        self.make_answer(self.other["token"], question["id"])

        deleted = self.client.delete(f"/questions/{question['id']}", token=self.owner["token"])
        self.assert_status(deleted, 204, "作者删除问题")
        self.assertIsNone(deleted.body)

        self.assert_status(self.client.get(f"/questions/{question['id']}"), 404, "删除后查看详情")
        self.assert_status(
            self.client.get(f"/questions/{question['id']}/answers"), 404, "删除后查看回答列表"
        )

    def test_non_owner_cannot_delete_question(self) -> None:
        question = self.make_question(self.owner["token"])
        response = self.client.delete(f"/questions/{question['id']}", token=self.other["token"])
        self.assert_status(response, 403, "他人删除问题")
        self.assert_status(self.client.get(f"/questions/{question['id']}"), 200, "问题仍存在")

    def test_delete_unknown_question_returns_404(self) -> None:
        response = self.client.delete("/questions/987654321", token=self.owner["token"])
        self.assert_status(response, 404, "删除不存在的问题")
        self.assert_error_code(response, "not_found")

    def test_create_question_validates_payload(self) -> None:
        cases = {
            "标题过短": {"title": "abc", "content": "这段正文足够长所以能通过校验"},
            "正文过短": {"title": "标题足够长", "content": "短"},
            "标签过多": {
                "title": "标题足够长",
                "content": "这段正文足够长所以能通过校验",
                "tags": ["a", "b", "c", "d", "e", "f"],
            },
        }
        for label, body in cases.items():
            with self.subTest(case=label):
                response = self.client.post("/questions", body=body, token=self.owner["token"])
                self.assert_status(response, 422, label)
                self.assert_error_code(response, "validation_error")


# ============================================================ 列表筛选 / 排序 / 分页
class QuestionQueryFlowTests(ApiTestCaseBase):
    def setUp(self) -> None:
        self.author = self.make_user("queryauthor")
        self.other = self.make_user("queryother")
        self.tag = f"qt{self.unique('g')[:8]}"
        self.keyword = f"kw{self.unique('k')[:8]}"
        self.first = self.make_question(
            self.author["token"], title=f"最早的问题 {self.keyword}", tags=[self.tag]
        )
        self.second = self.make_question(
            self.author["token"], title="第二个问题", category_slug="exam-prep", tags=[self.tag]
        )
        self.third = self.make_question(
            self.author["token"], title="最新问题", category_slug="career", tags=[self.tag]
        )
        self.make_answer(self.other["token"], self.second["id"])

    def list_items(self, **params):
        if "tag" not in params:
            params["tag"] = self.tag
        response = self.client.get("/questions", params=params)
        self.assert_status(response, 200, "问题列表")
        return response.body

    def test_list_shape_and_total(self) -> None:
        body = self.list_items(page_size=50)
        self.assert_page(body, total=3)
        item = body["items"][0]
        for key in ("id", "title", "content_preview", "author", "category", "tags", "views_count"):
            self.assertIn(key, item)
        self.assertNotIn("content", item, "列表不应返回完整正文")

    def test_filter_by_tag_and_category(self) -> None:
        self.assertEqual(self.list_items(category="exam-prep")["total"], 1)
        self.assertEqual(self.list_items(category="career")["total"], 1)
        self.assertEqual(self.list_items(tag=self.tag)["total"], 3)
        self.assertEqual(self.list_items(tag=f"missing{self.tag}")["total"], 0)

    def test_filter_by_keyword_matches_title(self) -> None:
        body = self.list_items(q=self.keyword, page_size=50)
        self.assertEqual(body["total"], 1)
        self.assertEqual(body["items"][0]["id"], self.first["id"])

    def test_filter_by_author_only_returns_that_author(self) -> None:
        body = self.list_items(author_id=self.other["id"])
        self.assertEqual(body["total"], 0, "该用户没有发过问题")
        mine = self.list_items(author_id=self.author["id"], page_size=50)
        self.assertEqual(mine["total"], 3)

    def test_filter_only_unanswered(self) -> None:
        body = self.list_items(only_unanswered="true", page_size=50)
        ids = {item["id"] for item in body["items"]}
        self.assertIn(self.first["id"], ids)
        self.assertNotIn(self.second["id"], ids, "已有回答的问题不应出现")

    def test_filter_by_solved_state(self) -> None:
        self.client.post(f"/questions/{self.third['id']}/solve", token=self.author["token"])
        solved = self.list_items(is_solved="true", page_size=50)
        self.assertEqual({item["id"] for item in solved["items"]}, {self.third["id"]})
        unsolved = self.list_items(is_solved="false", page_size=50)
        self.assertNotIn(self.third["id"], {item["id"] for item in unsolved["items"]})

    def test_sort_newest_and_oldest(self) -> None:
        newest = self.list_items(sort="newest", page_size=50)
        self.assertEqual(newest["items"][0]["id"], self.third["id"])
        oldest = self.list_items(sort="oldest", page_size=50)
        self.assertEqual(oldest["items"][0]["id"], self.first["id"])
        by_answers = self.list_items(sort="most_answers", page_size=50)
        self.assertEqual(by_answers["items"][0]["id"], self.second["id"])

    def test_pagination_metadata(self) -> None:
        first_page = self.list_items(page=1, page_size=2, sort="oldest")
        self.assert_page(first_page, total=3, page=1)
        self.assertEqual(first_page["pages"], 2)
        self.assertEqual(len(first_page["items"]), 2)
        self.assertFalse(first_page["has_prev"])
        self.assertTrue(first_page["has_next"])

        second_page = self.list_items(page=2, page_size=2, sort="oldest")
        self.assertEqual(len(second_page["items"]), 1)
        self.assertTrue(second_page["has_prev"])
        self.assertFalse(second_page["has_next"])

    def test_invalid_sort_returns_field_level_error(self) -> None:
        response = self.client.get("/questions", params={"sort": "; DROP TABLE questions"})
        self.assert_status(response, 422, "非法排序参数")
        self.assert_error_code(response, "validation_error")
        details = response.body["error"]["details"]
        self.assertTrue(details)
        self.assertEqual(details[0]["field"], "sort")

    def test_invalid_page_returns_validation_error(self) -> None:
        response = self.client.get("/questions", params={"page": 0})
        self.assert_status(response, 422, "页码非法")
        self.assert_error_code(response, "validation_error")

    def test_page_size_over_limit_is_rejected(self) -> None:
        response = self.client.get("/questions", params={"page_size": 500})
        self.assert_status(response, 422, "每页数量超出上限")
        self.assert_error_code(response, "validation_error")


# ============================================================ 回答增删改查
class AnswerFlowTests(ApiTestCaseBase):
    def setUp(self) -> None:
        self.author = self.make_user("aowner")
        self.answerer = self.make_user("aanswerer")
        self.stranger = self.make_user("astranger")
        self.question = self.make_question(self.author["token"])

    def test_create_answer_updates_counts(self) -> None:
        response = self.client.post(
            f"/questions/{self.question['id']}/answers",
            body={"content": "这是第一条回答，内容足够长。"},
            token=self.answerer["token"],
        )
        self.assert_status(response, 201, "发布回答")
        self.assertEqual(response.body["question_id"], self.question["id"])
        self.assertEqual(response.body["author"]["id"], self.answerer["id"])
        self.assertEqual(response.body["likes_count"], 0)
        self.assertFalse(response.body["is_accepted"])
        self.assertFalse(response.body["is_liked"])

        detail = self.client.get(f"/questions/{self.question['id']}")
        self.assertEqual(detail.body["answers_count"], 1, "回答数应 +1")

    def test_create_answer_requires_login(self) -> None:
        response = self.client.post(
            f"/questions/{self.question['id']}/answers", body={"content": "匿名回答内容"}
        )
        self.assert_unauthorized(response)

    def test_create_answer_on_missing_question_returns_404(self) -> None:
        response = self.client.post(
            "/questions/987654321/answers",
            body={"content": "回答不存在的问题"},
            token=self.answerer["token"],
        )
        self.assert_status(response, 404, "问题不存在")
        self.assert_error_code(response, "not_found")

    def test_answer_list_returns_question_context(self) -> None:
        self.make_answer(self.answerer["token"], self.question["id"], "第一条回答内容")
        self.make_answer(self.stranger["token"], self.question["id"], "第二条回答内容")

        response = self.client.get(f"/questions/{self.question['id']}/answers")
        self.assert_status(response, 200, "回答列表")
        body = response.body
        self.assertEqual(body["question_id"], self.question["id"])
        self.assertEqual(body["question_title"], self.question["title"])
        self.assertEqual(body["total"], 2)
        self.assertIsNone(body["accepted_answer_id"])
        for item in body["items"]:
            self.assertIn("content_preview", item)
            self.assertIn("author", item)

    def test_answer_list_sort_newest(self) -> None:
        first = self.make_answer(self.answerer["token"], self.question["id"], "先发布的回答")
        second = self.make_answer(self.stranger["token"], self.question["id"], "后发布的回答")
        newest = self.client.get(
            f"/questions/{self.question['id']}/answers", params={"sort": "newest"}
        )
        self.assertEqual(newest.body["items"][0]["id"], second["id"])
        oldest = self.client.get(f"/questions/{self.question['id']}/answers")
        self.assertEqual(oldest.body["items"][0]["id"], first["id"])

    def test_answer_detail_and_like_flag(self) -> None:
        answer = self.make_answer(self.answerer["token"], self.question["id"])
        anonymous = self.client.get(f"/answers/{answer['id']}")
        self.assertIsNone(anonymous.body["is_liked"], "未登录不返回点赞状态")
        logged = self.client.get(f"/answers/{answer['id']}", token=self.stranger["token"])
        self.assertFalse(logged.body["is_liked"])

    def test_author_can_update_answer(self) -> None:
        answer = self.make_answer(self.answerer["token"], self.question["id"])
        response = self.client.patch(
            f"/answers/{answer['id']}",
            body={"content": "更新后的回答内容"},
            token=self.answerer["token"],
        )
        self.assert_status(response, 200, "作者修改回答")
        self.assertEqual(response.body["content"], "更新后的回答内容")

    def test_non_author_cannot_modify_answer(self) -> None:
        answer = self.make_answer(self.answerer["token"], self.question["id"])
        response = self.client.patch(
            f"/answers/{answer['id']}", body={"content": "越权修改回答"}, token=self.stranger["token"]
        )
        self.assert_status(response, 403, "他人修改回答")
        self.assert_error_code(response, "forbidden")

    def test_author_can_delete_answer(self) -> None:
        answer = self.make_answer(self.answerer["token"], self.question["id"])
        deleted = self.client.delete(f"/answers/{answer['id']}", token=self.answerer["token"])
        self.assert_status(deleted, 204, "作者删除回答")
        self.assert_status(self.client.get(f"/answers/{answer['id']}"), 404, "删除后查看回答")
        detail = self.client.get(f"/questions/{self.question['id']}")
        self.assertEqual(detail.body["answers_count"], 0, "回答数应 -1")

    def test_non_author_cannot_delete_answer(self) -> None:
        answer = self.make_answer(self.answerer["token"], self.question["id"])
        response = self.client.delete(f"/answers/{answer['id']}", token=self.stranger["token"])
        self.assert_status(response, 403, "他人删除回答")

    def test_unknown_answer_returns_404(self) -> None:
        self.assert_status(self.client.get("/answers/987654321"), 404, "不存在的回答")


# ============================================================ 点赞与收藏
class InteractionFlowTests(ApiTestCaseBase):
    def setUp(self) -> None:
        self.author = self.make_user("iowner")
        self.voter = self.make_user("ivotter")
        self.question = self.make_question(self.author["token"])
        self.answer = self.make_answer(self.voter["token"], self.question["id"])

    def test_question_like_is_idempotent(self) -> None:
        first = self.client.put(f"/questions/{self.question['id']}/like", token=self.voter["token"])
        self.assert_status(first, 200, "点赞问题")
        self.assertTrue(first.body["liked"])
        self.assertEqual(first.body["likes_count"], 1)

        again = self.client.put(f"/questions/{self.question['id']}/like", token=self.voter["token"])
        self.assertEqual(again.body["likes_count"], 1, "重复点赞不应累加")

        detail = self.client.get(f"/questions/{self.question['id']}", token=self.voter["token"])
        self.assertTrue(detail.body["is_liked"])

        removed = self.client.delete(
            f"/questions/{self.question['id']}/like", token=self.voter["token"]
        )
        self.assert_status(removed, 200, "取消点赞")
        self.assertFalse(removed.body["liked"])
        self.assertEqual(removed.body["likes_count"], 0)

        twice = self.client.delete(
            f"/questions/{self.question['id']}/like", token=self.voter["token"]
        )
        self.assertEqual(twice.body["likes_count"], 0, "重复取消不应变成负数")

    def test_question_favorite_and_my_favorites(self) -> None:
        added = self.client.put(
            f"/questions/{self.question['id']}/favorite", token=self.voter["token"]
        )
        self.assert_status(added, 200, "收藏问题")
        self.assertTrue(added.body["favorited"])
        self.assertEqual(added.body["favorites_count"], 1)

        detail = self.client.get(f"/questions/{self.question['id']}", token=self.voter["token"])
        self.assertTrue(detail.body["is_favorited"])

        favorites = self.client.get("/me/favorites", token=self.voter["token"])
        self.assert_status(favorites, 200, "我的收藏")
        self.assertEqual(favorites.body["total"], 1)
        item = favorites.body["items"][0]
        self.assertEqual(item["target_type"], "question")
        self.assertEqual(item["target_id"], self.question["id"])
        self.assertEqual(item["title"], self.question["title"])

    def test_answer_favorite_includes_question_context(self) -> None:
        added = self.client.put(
            f"/answers/{self.answer['id']}/favorite", token=self.author["token"]
        )
        self.assert_status(added, 200, "收藏回答")
        self.assertEqual(added.body["favorites_count"], 1)

        favorites = self.client.get(
            "/me/favorites", params={"target_type": "answer"}, token=self.author["token"]
        )
        self.assertEqual(favorites.body["total"], 1)
        item = favorites.body["items"][0]
        self.assertEqual(item["target_type"], "answer")
        self.assertEqual(item["target_id"], self.answer["id"])
        self.assertEqual(item["question_id"], self.question["id"])
        self.assertEqual(item["title"], self.question["title"])

        questions_only = self.client.get(
            "/me/favorites", params={"target_type": "question"}, token=self.author["token"]
        )
        self.assertEqual(questions_only.body["total"], 0, "按类型筛选应互不影响")

    def test_answer_like_flow(self) -> None:
        liked = self.client.put(f"/answers/{self.answer['id']}/like", token=self.author["token"])
        self.assert_status(liked, 200, "点赞回答")
        self.assertEqual(liked.body["likes_count"], 1)

        detail = self.client.get(f"/answers/{self.answer['id']}", token=self.author["token"])
        self.assertTrue(detail.body["is_liked"])

        unliked = self.client.delete(
            f"/answers/{self.answer['id']}/like", token=self.author["token"]
        )
        self.assertEqual(unliked.body["likes_count"], 0)

    def test_interactions_require_login(self) -> None:
        for method, path in (
            ("PUT", f"/questions/{self.question['id']}/like"),
            ("DELETE", f"/questions/{self.question['id']}/like"),
            ("PUT", f"/questions/{self.question['id']}/favorite"),
            ("DELETE", f"/questions/{self.question['id']}/favorite"),
        ):
            with self.subTest(method=method, path=path):
                response = self.client.request(method, path)
                self.assert_unauthorized(response)

    def test_like_unknown_question_returns_404(self) -> None:
        response = self.client.put("/questions/987654321/like", token=self.voter["token"])
        self.assert_status(response, 404, "点赞不存在的问题")
        self.assert_error_code(response, "not_found")

    def test_my_favorites_requires_login(self) -> None:
        self.assert_unauthorized(self.client.get("/me/favorites"))


# ============================================================ 已解决与采纳回答
class ResolveFlowTests(ApiTestCaseBase):
    def setUp(self) -> None:
        self.author = self.make_user("rowner")
        self.answerer = self.make_user("ranswerer")
        self.stranger = self.make_user("rstranger")
        self.question = self.make_question(self.author["token"])
        self.answer = self.make_answer(self.answerer["token"], self.question["id"])

    def test_author_can_mark_and_unmark_solved(self) -> None:
        solved = self.client.post(
            f"/questions/{self.question['id']}/solve", token=self.author["token"]
        )
        self.assert_status(solved, 200, "标记已解决")
        self.assertTrue(solved.body["is_solved"])

        unsolved = self.client.delete(
            f"/questions/{self.question['id']}/solve", token=self.author["token"]
        )
        self.assert_status(unsolved, 200, "取消已解决")
        self.assertFalse(unsolved.body["is_solved"])

    def test_non_author_cannot_mark_solved(self) -> None:
        response = self.client.post(
            f"/questions/{self.question['id']}/solve", token=self.stranger["token"]
        )
        self.assert_status(response, 403, "他人标记已解决")
        self.assert_error_code(response, "forbidden")

    def test_author_can_accept_answer(self) -> None:
        response = self.client.post(
            f"/questions/{self.question['id']}/accept",
            body={"answer_id": self.answer["id"]},
            token=self.author["token"],
        )
        self.assert_status(response, 200, "采纳回答")
        self.assertEqual(response.body["accepted_answer_id"], self.answer["id"])
        self.assertTrue(response.body["is_solved"], "采纳后应自动标记已解决")

        listed = self.client.get(f"/questions/{self.question['id']}/answers")
        self.assertEqual(listed.body["accepted_answer_id"], self.answer["id"])
        accepted = [item for item in listed.body["items"] if item["is_accepted"]]
        self.assertEqual([item["id"] for item in accepted], [self.answer["id"]])

    def test_accept_switches_between_answers(self) -> None:
        second = self.make_answer(self.stranger["token"], self.question["id"], "另一条回答内容")
        self.client.post(
            f"/questions/{self.question['id']}/accept",
            body={"answer_id": self.answer["id"]},
            token=self.author["token"],
        )
        switched = self.client.post(
            f"/questions/{self.question['id']}/accept",
            body={"answer_id": second["id"]},
            token=self.author["token"],
        )
        self.assertEqual(switched.body["accepted_answer_id"], second["id"])
        listed = self.client.get(f"/questions/{self.question['id']}/answers")
        accepted = [item["id"] for item in listed.body["items"] if item["is_accepted"]]
        self.assertEqual(accepted, [second["id"]], "同一问题最多只有一个采纳回答")

    def test_accept_answer_from_another_question_is_rejected(self) -> None:
        other_question = self.make_question(self.author["token"])
        foreign = self.make_answer(self.stranger["token"], other_question["id"], "别的问题下的回答")
        response = self.client.post(
            f"/questions/{self.question['id']}/accept",
            body={"answer_id": foreign["id"]},
            token=self.author["token"],
        )
        self.assert_status(response, 400, "采纳不属于该问题的回答")
        self.assert_error_code(response, "answer_question_mismatch")

    def test_accept_requires_question_author(self) -> None:
        response = self.client.post(
            f"/questions/{self.question['id']}/accept",
            body={"answer_id": self.answer["id"]},
            token=self.stranger["token"],
        )
        self.assert_status(response, 403, "他人采纳回答")

    def test_accept_unknown_answer_returns_404(self) -> None:
        response = self.client.post(
            f"/questions/{self.question['id']}/accept",
            body={"answer_id": 987654321},
            token=self.author["token"],
        )
        self.assert_status(response, 404, "采纳不存在的回答")
        self.assert_error_code(response, "not_found")

    def test_cancel_accept_without_accepted_answer_returns_400(self) -> None:
        response = self.client.delete(
            f"/questions/{self.question['id']}/accept", token=self.author["token"]
        )
        self.assert_status(response, 400, "尚未采纳任何回答")
        self.assert_error_code(response, "no_accepted_answer")

    def test_cancel_accept_clears_flags(self) -> None:
        self.client.post(
            f"/questions/{self.question['id']}/accept",
            body={"answer_id": self.answer["id"]},
            token=self.author["token"],
        )
        response = self.client.delete(
            f"/questions/{self.question['id']}/accept", token=self.author["token"]
        )
        self.assert_status(response, 200, "取消采纳")
        self.assertIsNone(response.body["accepted_answer_id"])
        self.assertFalse(response.body["is_solved"])

    def test_deleting_accepted_answer_keeps_solved_state(self) -> None:
        self.client.post(
            f"/questions/{self.question['id']}/accept",
            body={"answer_id": self.answer["id"]},
            token=self.author["token"],
        )
        self.client.delete(f"/answers/{self.answer['id']}", token=self.answerer["token"])
        detail = self.client.get(f"/questions/{self.question['id']}")
        self.assertIsNone(detail.body["accepted_answer_id"], "采纳的回答被删应清空采纳标记")
        self.assertTrue(detail.body["is_solved"], "已解决状态由提问者决定，不受回答删除影响")


# ============================================================ 搜索
class SearchFlowTests(ApiTestCaseBase):
    def setUp(self) -> None:
        self.author = self.make_user("searchauthor")
        self.keyword = f"zx{self.unique('s')[:8]}"
        self.question = self.make_question(
            self.author["token"], title=f"关于 {self.keyword} 的问题"
        )
        self.answer = self.make_answer(
            self.author["token"], self.question["id"], f"回答里也包含 {self.keyword} 这个词"
        )

    def test_search_returns_questions_and_answers(self) -> None:
        response = self.client.get("/search", params={"q": self.keyword})
        self.assert_status(response, 200, "搜索")
        self.assertEqual(response.body["query"], self.keyword)
        self.assertEqual(response.body["questions"]["total"], 1)
        self.assertEqual(response.body["answers"]["total"], 1)
        self.assertEqual(response.body["questions"]["items"][0]["id"], self.question["id"])
        self.assertEqual(response.body["answers"]["items"][0]["id"], self.answer["id"])

    def test_search_type_filter(self) -> None:
        questions_only = self.client.get("/search", params={"q": self.keyword, "type": "question"})
        self.assertEqual(questions_only.body["questions"]["total"], 1)
        self.assertEqual(questions_only.body["answers"]["total"], 0)

        answers_only = self.client.get("/search", params={"q": self.keyword, "type": "answer"})
        self.assertEqual(answers_only.body["questions"]["total"], 0)
        self.assertEqual(answers_only.body["answers"]["total"], 1)

    def test_search_without_keyword_is_rejected(self) -> None:
        response = self.client.get("/search")
        self.assert_status(response, 422, "缺少关键词")
        self.assert_error_code(response, "validation_error")

    def test_search_with_no_match_returns_empty_pages(self) -> None:
        response = self.client.get("/search", params={"q": self.unique("none")})
        self.assert_status(response, 200, "无结果搜索")
        self.assertEqual(response.body["questions"]["total"], 0)
        self.assertEqual(response.body["answers"]["total"], 0)


# ============================================================ 未登录访问受保护接口
class AuthGateTests(ApiTestCaseBase):
    """所有需要登录的接口都必须返回 401，而不是 404 / 500。"""

    CASES = [
        ("GET", "/auth/me", None),
        ("PATCH", "/auth/me", {"nickname": "新昵称"}),
        ("PUT", "/auth/password", {"old_password": DEFAULT_PASSWORD, "new_password": "NewPass45678"}),
        ("GET", "/me/favorites", None),
        ("POST", "/questions", {"title": "标题足够长", "content": "这段正文足够长所以能通过校验"}),
        ("PATCH", "/questions/1", {"title": "标题足够长"}),
        ("DELETE", "/questions/1", None),
        ("POST", "/questions/1/solve", None),
        ("DELETE", "/questions/1/solve", None),
        ("POST", "/questions/1/accept", {"answer_id": 1}),
        ("DELETE", "/questions/1/accept", None),
        ("POST", "/questions/1/answers", {"content": "匿名回答内容"}),
        ("PUT", "/questions/1/like", None),
        ("DELETE", "/questions/1/like", None),
        ("PUT", "/questions/1/favorite", None),
        ("DELETE", "/questions/1/favorite", None),
        ("PATCH", "/answers/1", {"content": "修改后的回答内容"}),
        ("DELETE", "/answers/1", None),
        ("PUT", "/answers/1/like", None),
        ("DELETE", "/answers/1/like", None),
        ("PUT", "/answers/1/favorite", None),
        ("DELETE", "/answers/1/favorite", None),
    ]

    def test_protected_endpoints_require_login(self) -> None:
        for method, path, body in self.CASES:
            with self.subTest(method=method, path=path):
                response = self.client.request(method, path, body=body)
                self.assert_unauthorized(response)

    def test_garbage_token_is_rejected(self) -> None:
        for path in ("/auth/me", "/me/favorites"):
            with self.subTest(path=path):
                response = self.client.get(path, token="not-a-real-token")
                self.assert_unauthorized(response)


# ============================================================ 完整业务流程
class FullLifecycleTests(ApiTestCaseBase):
    """模拟前端一次完整使用流程，作为端到端冒烟测试。"""

    def test_full_flow_from_register_to_accept(self) -> None:
        keyword = f"life{self.unique('f')[:8]}"

        asker = self.make_user("lifeasker")
        helper = self.make_user("lifehelper")

        question = self.make_question(
            asker["token"],
            title=f"大一新生如何选课 {keyword}",
            content="我是大一新生，想了解选课的流程和注意事项，谢谢！",
            category_slug="course-selection",
            tags=[keyword],
        )
        answer = self.make_answer(
            helper["token"], question["id"], "建议先看培养方案，再参考学长学姐的经验。"
        )

        found = self.client.get("/search", params={"q": keyword})
        self.assertEqual(found.body["questions"]["total"], 1)
        self.assertEqual(found.body["questions"]["items"][0]["id"], question["id"])

        self.client.put(f"/answers/{answer['id']}/like", token=asker["token"])
        accepted = self.client.post(
            f"/questions/{question['id']}/accept",
            body={"answer_id": answer["id"]},
            token=asker["token"],
        )
        self.assert_status(accepted, 200, "采纳回答")
        self.assertTrue(accepted.body["is_solved"])
        self.assertEqual(accepted.body["accepted_answer_id"], answer["id"])

        solved_list = self.client.get(
            "/questions", params={"category": "course-selection", "is_solved": "true"}
        )
        self.assertIn(question["id"], {item["id"] for item in solved_list.body["items"]})

        helper_profile = self.client.get(f"/users/{helper['id']}")
        self.assertEqual(helper_profile.body["answers_count"], 1)

        detail = self.client.get(f"/questions/{question['id']}", token=helper["token"])
        self.assertTrue(detail.body["is_solved"])
        self.assertEqual(detail.body["accepted_answer_id"], answer["id"])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
