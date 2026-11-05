"""接口契约测试（同步执行，不需要事件循环，也不需要 socket）。

为什么单独做这一层：
    tests/test_health.py、tests/test_auth.py、tests/test_api_flows.py 会真的走
    ASGI / HTTP 收发请求，需要 asyncio 事件循环；在禁止 loopback socket 的环境里
    （部分沙箱、内网策略）这类测试会直接卡住，无法运行。

本文件只验证「不启动服务器也能确定」的接口契约，因此在任何环境都能跑：

    * OpenAPI 文档能否正常生成、是否包含全部核心接口
    * 需要登录的接口是否声明了 HTTPBearer（/docs 的 Authorize 按钮依赖它）
    * 鉴权依赖 get_current_user / get_optional_user 的行为
    * 请求模型的校验规则（用户名、邮箱、密码强度、标题/正文长度、标签数量等）
    * 排序白名单、统一错误结构、分页结构、CORS 中间件配置

运行：
    python -m unittest tests.test_api_contract -v
"""

from __future__ import annotations

import os
import unittest
from datetime import timedelta
from typing import Any, Dict, List, Optional, Tuple

# 保证测试不受 backend/.env 里 MUC_QA_ENV 的影响（load_env_file 使用 setdefault）
os.environ.setdefault("MUC_QA_ENV", "test")

from fastapi.security import HTTPAuthorizationCredentials  # noqa: E402
from pydantic import ValidationError  # noqa: E402
from starlette.requests import Request  # noqa: E402

from app.api import deps  # noqa: E402
from app.core.context import CurrentUser  # noqa: E402
from app.core.errors import (  # noqa: E402
    AppError,
    bad_request,
    conflict,
    forbidden,
    not_found,
    unauthorized,
    validation_failed,
)
from app.core.pagination import Page  # noqa: E402
from app.core.tokens import create_access_token  # noqa: E402
from app.core.utils import utc_now  # noqa: E402
from app.main import create_app  # noqa: E402
from app.repositories import answers as answers_repo  # noqa: E402
from app.repositories import questions as questions_repo  # noqa: E402
from app.schemas.answer import AnswerCreateRequest  # noqa: E402
from app.schemas.auth import LoginRequest, PasswordChangeRequest, RegisterRequest  # noqa: E402
from app.schemas.question import QuestionCreateRequest  # noqa: E402
from app.schemas.user import UserUpdateRequest  # noqa: E402
from tests.support import TEST_SETTINGS, CoreTestCase  # noqa: E402

# 全部核心接口：任何一个漏掉都说明路由被误删或改动
CORE_PATHS = [
    "/",
    "/api/v1/health",
    "/api/v1/auth/register",
    "/api/v1/auth/login",
    "/api/v1/auth/me",
    "/api/v1/auth/password",
    "/api/v1/categories",
    "/api/v1/tags",
    "/api/v1/search",
    "/api/v1/me/favorites",
    "/api/v1/questions",
    "/api/v1/questions/{question_id}",
    "/api/v1/questions/{question_id}/answers",
    "/api/v1/questions/{question_id}/solve",
    "/api/v1/questions/{question_id}/accept",
    "/api/v1/questions/{question_id}/like",
    "/api/v1/questions/{question_id}/favorite",
    "/api/v1/answers/{answer_id}",
    "/api/v1/answers/{answer_id}/like",
    "/api/v1/answers/{answer_id}/favorite",
    "/api/v1/users/{user_id}",
    "/api/v1/users/{user_id}/questions",
    "/api/v1/users/{user_id}/answers",
]

# 需要登录才能调用的接口（OpenAPI 中必须声明 security）
PROTECTED_OPERATIONS = {
    "GET /api/v1/auth/me",
    "PATCH /api/v1/auth/me",
    "PUT /api/v1/auth/password",
    "GET /api/v1/me/favorites",
    "POST /api/v1/questions",
    "PATCH /api/v1/questions/{question_id}",
    "DELETE /api/v1/questions/{question_id}",
    "POST /api/v1/questions/{question_id}/solve",
    "DELETE /api/v1/questions/{question_id}/solve",
    "POST /api/v1/questions/{question_id}/accept",
    "DELETE /api/v1/questions/{question_id}/accept",
    "POST /api/v1/questions/{question_id}/answers",
    "PUT /api/v1/questions/{question_id}/like",
    "DELETE /api/v1/questions/{question_id}/like",
    "PUT /api/v1/questions/{question_id}/favorite",
    "DELETE /api/v1/questions/{question_id}/favorite",
    "PATCH /api/v1/answers/{answer_id}",
    "DELETE /api/v1/answers/{answer_id}",
    "PUT /api/v1/answers/{answer_id}/like",
    "DELETE /api/v1/answers/{answer_id}/like",
    "PUT /api/v1/answers/{answer_id}/favorite",
    "DELETE /api/v1/answers/{answer_id}/favorite",
}

# 未登录也能访问的接口（不应声明 security）
PUBLIC_OPERATIONS = {
    "GET /",
    "GET /api/v1/health",
    "POST /api/v1/auth/register",
    "POST /api/v1/auth/login",
    "GET /api/v1/categories",
    "GET /api/v1/tags",
    "GET /api/v1/search",
    "GET /api/v1/questions",
    "GET /api/v1/questions/{question_id}",
    "GET /api/v1/questions/{question_id}/answers",
    "GET /api/v1/answers/{answer_id}",
    "GET /api/v1/users/{user_id}",
    "GET /api/v1/users/{user_id}/questions",
    "GET /api/v1/users/{user_id}/answers",
}

HTTP_METHODS = ("get", "post", "put", "patch", "delete")


def make_request(authorization: Optional[str] = None) -> Request:
    """构造一个最小可用的 ASGI scope，用来在同步代码里调用依赖。"""
    headers: List[Tuple[bytes, bytes]] = []
    if authorization is not None:
        headers.append((b"authorization", authorization.encode("latin-1")))
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/api/v1/auth/me",
            "raw_path": b"/api/v1/auth/me",
            "query_string": b"",
            "headers": headers,
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
        }
    )


def operations_of(spec: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """把 OpenAPI 展平成 {"GET /path": operation} 方便断言。"""
    result: Dict[str, Dict[str, Any]] = {}
    for path, item in spec["paths"].items():
        for method, operation in item.items():
            if method.lower() in HTTP_METHODS:
                result[f"{method.upper()} {path}"] = operation
    return result


# ============================================================ OpenAPI 契约
class OpenApiContractTests(unittest.TestCase):
    """文档能生成、接口齐全、安全方案声明正确。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = create_app(TEST_SETTINGS)
        cls.spec = cls.app.openapi()
        cls.operations = operations_of(cls.spec)

    def test_spec_has_expected_metadata(self) -> None:
        self.assertEqual(self.spec["openapi"].split(".")[0], "3", "应为 OpenAPI 3.x")
        self.assertIn("MUC_QA", self.spec["info"]["title"])
        self.assertTrue(self.spec["info"]["version"])

    def test_every_core_path_is_documented(self) -> None:
        missing = [path for path in CORE_PATHS if path not in self.spec["paths"]]
        self.assertEqual(missing, [], f"OpenAPI 中缺少接口：{missing}")

    def test_every_operation_has_summary_tags_and_unique_id(self) -> None:
        for name, operation in self.operations.items():
            with self.subTest(operation=name):
                self.assertTrue(operation.get("summary"), f"{name} 缺少 summary")
                self.assertTrue(operation.get("tags"), f"{name} 缺少 tags")
        operation_ids = [op["operationId"] for op in self.operations.values()]
        self.assertEqual(
            len(operation_ids), len(set(operation_ids)), "operationId 出现重复"
        )

    def test_bearer_security_scheme_is_declared(self) -> None:
        schemes = self.spec["components"].get("securitySchemes") or {}
        self.assertIn("HTTPBearer", schemes, "/docs 的 Authorize 按钮需要该安全方案")
        scheme = schemes["HTTPBearer"]
        self.assertEqual(scheme["type"], "http")
        self.assertEqual(scheme["scheme"], "bearer")

    def test_protected_operations_declare_bearer(self) -> None:
        for name in sorted(PROTECTED_OPERATIONS):
            with self.subTest(operation=name):
                operation = self.operations.get(name)
                self.assertIsNotNone(operation, f"{name} 不存在")
                self.assertEqual(
                    operation.get("security"), [{"HTTPBearer": []}], f"{name} 未声明需要登录"
                )

    def test_public_operations_are_not_marked_as_protected(self) -> None:
        for name in sorted(PUBLIC_OPERATIONS):
            with self.subTest(operation=name):
                operation = self.operations.get(name)
                self.assertIsNotNone(operation, f"{name} 不存在")
                self.assertIsNone(operation.get("security"), f"{name} 不应要求登录")

    def test_operation_sets_match_expectation(self) -> None:
        documented = set(self.operations)
        expected = PROTECTED_OPERATIONS | PUBLIC_OPERATIONS
        self.assertEqual(
            documented - expected,
            set(),
            "出现了未在契约中登记的接口，请同步更新 PROTECTED_OPERATIONS / PUBLIC_OPERATIONS",
        )
        self.assertEqual(expected - documented, set(), "契约中登记的接口在文档里找不到")

    def test_protected_post_documents_error_responses(self) -> None:
        responses = self.operations["POST /api/v1/questions"]["responses"]
        for status_code in ("201", "401", "403", "404", "409", "422"):
            self.assertIn(status_code, responses, f"缺少 {status_code} 响应说明")
        ref = responses["401"]["content"]["application/json"]["schema"]["$ref"]
        self.assertTrue(ref.endswith("ErrorResponse"), f"401 应返回统一错误结构，实际 {ref}")

    def test_list_endpoints_expose_page_schema(self) -> None:
        expected = {
            "GET /api/v1/questions": "Page_QuestionBrief_",
            "GET /api/v1/questions/{question_id}/answers": "AnswerListResponse",
            "GET /api/v1/search": "SearchResponse",
            "GET /api/v1/me/favorites": "Page_FavoriteItem_",
            "GET /api/v1/users/{user_id}/questions": "Page_QuestionBrief_",
        }
        for name, schema_name in expected.items():
            with self.subTest(operation=name):
                ref = self.operations[name]["responses"]["200"]["content"]["application/json"][
                    "schema"
                ]["$ref"]
                self.assertTrue(
                    ref.endswith(schema_name), f"{name} 应返回 {schema_name}，实际 {ref}"
                )

    def test_auth_endpoints_use_expected_request_models(self) -> None:
        expected = {
            "POST /api/v1/auth/register": "RegisterRequest",
            "POST /api/v1/auth/login": "LoginRequest",
            "PUT /api/v1/auth/password": "PasswordChangeRequest",
        }
        for name, schema_name in expected.items():
            with self.subTest(operation=name):
                ref = self.operations[name]["requestBody"]["content"]["application/json"][
                    "schema"
                ]["$ref"]
                self.assertTrue(ref.endswith(schema_name), f"{name} 请求体应为 {schema_name}")

    def test_cors_middleware_uses_configured_origins(self) -> None:
        cors = [m for m in self.app.user_middleware if m.cls.__name__ == "CORSMiddleware"]
        self.assertEqual(len(cors), 1, "应且仅应装载一次 CORS 中间件")
        kwargs = cors[0].kwargs
        self.assertEqual(kwargs["allow_origins"], list(TEST_SETTINGS.cors_origins))
        self.assertTrue(kwargs["allow_credentials"])


# ============================================================ 鉴权依赖行为
class AuthDependencyTests(CoreTestCase):
    """直接调用鉴权依赖，验证未启动服务器时也能确定的行为。"""

    def setUp(self) -> None:
        self.user, self.viewer, self.token = self.new_user("deptest")

    def call_current_user(
        self, authorization: Optional[str], credentials: Optional[Any] = None
    ) -> CurrentUser:
        with self.session() as session:
            return deps.get_current_user(
                credentials=credentials,
                request=make_request(authorization),
                session=session,
                settings=self.settings,
            )

    def call_optional_user(self, authorization: Optional[str]) -> Optional[CurrentUser]:
        with self.session() as session:
            return deps.get_optional_user(
                request=make_request(authorization),
                session=session,
                settings=self.settings,
            )

    def test_valid_bearer_token_returns_current_user(self) -> None:
        user = self.call_current_user(f"Bearer {self.token}")
        self.assertEqual(user.id, self.viewer.id)
        self.assertEqual(user.username, self.user["username"])
        self.assertEqual(user.role, "student")

    def test_scheme_is_case_insensitive(self) -> None:
        self.assertEqual(self.call_current_user(f"bearer {self.token}").id, self.viewer.id)

    def test_missing_header_is_unauthorized(self) -> None:
        with self.assertRaises(AppError) as ctx:
            self.call_current_user(None)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.code, "unauthorized")
        self.assertEqual(ctx.exception.headers, {"WWW-Authenticate": "Bearer"})

    def test_malformed_headers_are_unauthorized(self) -> None:
        for header in ("", "Bearer", "Bearer   ", "Token abc", "Basic dXNlcjpwYXNz", self.token):
            with self.subTest(header=header):
                with self.assertRaises(AppError) as ctx:
                    self.call_current_user(header)
                self.assertEqual(ctx.exception.status_code, 401)

    def test_tampered_signature_is_rejected(self) -> None:
        flipped = self.token[:-2] + ("aa" if not self.token.endswith("aa") else "bb")
        with self.assertRaises(AppError) as ctx:
            self.call_current_user(f"Bearer {flipped}")
        self.assertEqual(ctx.exception.status_code, 401)

    def test_garbage_tokens_are_rejected(self) -> None:
        for token in ("not-a-token", "a.b.c", "....", "e30.e30.e30"):
            with self.subTest(token=token):
                with self.assertRaises(AppError) as ctx:
                    self.call_current_user(f"Bearer {token}")
                self.assertEqual(ctx.exception.status_code, 401)

    def test_expired_token_is_rejected(self) -> None:
        expired = create_access_token(
            subject=self.viewer.id,
            secret=self.settings.secret_key,
            expires_in_seconds=60,
            extra_claims={"username": self.user["username"]},
            issued_at=utc_now() - timedelta(days=3),
        )
        with self.assertRaises(AppError) as ctx:
            self.call_current_user(f"Bearer {expired}")
        self.assertEqual(ctx.exception.status_code, 401)

    def test_token_signed_with_other_secret_is_rejected(self) -> None:
        forged = create_access_token(
            subject=self.viewer.id,
            secret="a-completely-different-secret-key",
            expires_in_seconds=3600,
        )
        with self.assertRaises(AppError) as ctx:
            self.call_current_user(f"Bearer {forged}")
        self.assertEqual(ctx.exception.status_code, 401)

    def test_token_of_unknown_user_is_rejected(self) -> None:
        ghost = create_access_token(
            subject=987654321,
            secret=self.settings.secret_key,
            expires_in_seconds=3600,
            extra_claims={"username": "ghost"},
        )
        with self.assertRaises(AppError) as ctx:
            self.call_current_user(f"Bearer {ghost}")
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.code, "unauthorized")

    def test_inactive_account_is_forbidden(self) -> None:
        with self.session() as session:
            session.execute("UPDATE users SET is_active = 0 WHERE id = ?", (self.viewer.id,))
        with self.assertRaises(AppError) as ctx:
            self.call_current_user(f"Bearer {self.token}")
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertEqual(ctx.exception.code, "forbidden")

    def test_credentials_object_takes_precedence_over_header(self) -> None:
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=self.token)
        user = self.call_current_user("Bearer garbage.token.here", credentials=credentials)
        self.assertEqual(user.id, self.viewer.id)

    def test_optional_user_is_none_when_anonymous(self) -> None:
        self.assertIsNone(self.call_optional_user(None))
        self.assertIsNone(self.call_optional_user(""))
        self.assertIsNone(self.call_optional_user("Basic dXNlcjpwYXNz"))

    def test_optional_user_ignores_invalid_token(self) -> None:
        self.assertIsNone(self.call_optional_user("Bearer not-a-token"))
        self.assertIsNone(self.call_optional_user("Bearer a.b.c"))

    def test_optional_user_returns_user_when_token_valid(self) -> None:
        user = self.call_optional_user(f"Bearer {self.token}")
        assert user is not None
        self.assertEqual(user.id, self.viewer.id)


# ============================================================ 请求模型校验
class RequestSchemaTests(unittest.TestCase):
    """请求模型的校验规则，与 HTTP 层 422 的行为一一对应。"""

    def test_register_normalizes_email_to_lowercase(self) -> None:
        payload = RegisterRequest(
            username="Zhangsan_1", email="ZhangSan@Example.COM", password="Test12345"
        )
        self.assertEqual(payload.email, "zhangsan@example.com")
        self.assertEqual(payload.username, "Zhangsan_1")
        self.assertEqual(payload.nickname, None)

    def test_register_rejects_invalid_username(self) -> None:
        for username in ("ab", "with space", "中文用户名", "a" * 21, "has-dash", "me", "ROOT"):
            with self.subTest(username=username):
                with self.assertRaises(ValidationError):
                    RegisterRequest(username=username, email="a@b.com", password="Test12345")

    def test_register_rejects_invalid_email(self) -> None:
        for email in ("not-an-email", "a@b", "@example.com", "a b@example.com", "a@b.c"):
            with self.subTest(email=email):
                with self.assertRaises(ValidationError):
                    RegisterRequest(username="goodname", email=email, password="Test12345")

    def test_register_rejects_weak_passwords(self) -> None:
        cases = {"过短": "Ab1", "纯字母": "abcdefgh", "纯数字": "123456789", "常见弱口令": "password1"}
        for label, password in cases.items():
            with self.subTest(case=label):
                with self.assertRaises(ValidationError):
                    RegisterRequest(username="goodname", email="a@b.com", password=password)

    def test_login_accepts_identifier_username_or_email(self) -> None:
        self.assertEqual(
            LoginRequest(identifier="zs", password="x").login_identifier, "zs"
        )
        self.assertEqual(
            LoginRequest(username="zs", password="x").login_identifier, "zs"
        )
        self.assertEqual(
            LoginRequest(email="zs@example.com", password="x").login_identifier, "zs@example.com"
        )

    def test_login_requires_one_identifier(self) -> None:
        with self.assertRaises(ValidationError):
            LoginRequest(password="whatever")

    def test_password_change_rejects_same_password(self) -> None:
        with self.assertRaises(ValidationError):
            PasswordChangeRequest(old_password="Test12345", new_password="Test12345")

    def test_password_change_rejects_weak_new_password(self) -> None:
        with self.assertRaises(ValidationError):
            PasswordChangeRequest(old_password="Test12345", new_password="abcdefgh")

    def test_password_change_accepts_valid_pair(self) -> None:
        payload = PasswordChangeRequest(old_password="Test12345", new_password="NewPass45678")
        self.assertEqual(payload.new_password, "NewPass45678")

    def test_question_enforces_title_and_content_length(self) -> None:
        with self.assertRaises(ValidationError):
            QuestionCreateRequest(title="abc", content="这是一段足够长的正文")
        with self.assertRaises(ValidationError):
            QuestionCreateRequest(title="正常标题", content="太短")
        with self.assertRaises(ValidationError):
            QuestionCreateRequest(title="正常标题", content="   ")

    def test_question_normalizes_tags(self) -> None:
        payload = QuestionCreateRequest(
            title="正常标题", content="这是一段足够长的正文", tags=["#C++", "c++", "  Python  "]
        )
        self.assertEqual(payload.tags, ["C++", "Python"])

    def test_question_rejects_too_many_tags(self) -> None:
        with self.assertRaises(ValidationError):
            QuestionCreateRequest(
                title="正常标题",
                content="这是一段足够长的正文",
                tags=["t1", "t2", "t3", "t4", "t5", "t6"],
            )

    def test_question_rejects_overlong_tag(self) -> None:
        with self.assertRaises(ValidationError):
            QuestionCreateRequest(
                title="正常标题", content="这是一段足够长的正文", tags=["x" * 21]
            )

    def test_answer_requires_meaningful_content(self) -> None:
        with self.assertRaises(ValidationError):
            AnswerCreateRequest(content=" ")
        with self.assertRaises(ValidationError):
            AnswerCreateRequest(content="a")
        self.assertEqual(AnswerCreateRequest(content="  有内容  ").content, "有内容")

    def test_user_update_validates_avatar_and_nickname(self) -> None:
        with self.assertRaises(ValidationError):
            UserUpdateRequest(avatar_url="javascript:alert(1)")
        with self.assertRaises(ValidationError):
            UserUpdateRequest(avatar_url="ftp://example.com/a.png")
        with self.assertRaises(ValidationError):
            UserUpdateRequest(nickname="a")
        payload = UserUpdateRequest(avatar_url="https://example.com/a.png", nickname="小张")
        self.assertEqual(payload.avatar_url, "https://example.com/a.png")
        self.assertEqual(payload.nickname, "小张")

    def test_user_update_blank_becomes_none(self) -> None:
        payload = UserUpdateRequest(nickname="   ", bio="  ", avatar_url="  ")
        self.assertIsNone(payload.nickname)
        self.assertIsNone(payload.bio)
        self.assertIsNone(payload.avatar_url)


# ============================================================ 排序白名单
class SortWhitelistTests(unittest.TestCase):
    """sort 参数只允许白名单取值，非法值一律 422，避免 SQL 注入。"""

    def test_question_sort_options(self) -> None:
        for sort in (
            "newest",
            "oldest",
            "updated",
            "hottest",
            "most_answers",
            "most_views",
            "most_likes",
        ):
            with self.subTest(sort=sort):
                self.assertTrue(questions_repo.sort_expression(sort))

    def test_question_sort_defaults_to_newest(self) -> None:
        self.assertEqual(
            questions_repo.sort_expression(None), questions_repo.SORT_EXPRESSIONS["newest"]
        )

    def test_question_sort_is_case_insensitive(self) -> None:
        self.assertEqual(
            questions_repo.sort_expression(" NEWEST "),
            questions_repo.SORT_EXPRESSIONS["newest"],
        )

    def test_question_invalid_sort_raises_validation_error(self) -> None:
        for sort in ("; DROP TABLE questions", "views", "created_at", "1=1"):
            with self.subTest(sort=sort):
                with self.assertRaises(AppError) as ctx:
                    questions_repo.sort_expression(sort)
                self.assertEqual(ctx.exception.status_code, 422)
                self.assertEqual(ctx.exception.code, "validation_error")
                self.assertEqual(ctx.exception.details[0]["field"], "sort")

    def test_answer_sort_options(self) -> None:
        for sort in ("oldest", "newest", "hottest"):
            with self.subTest(sort=sort):
                self.assertTrue(answers_repo.sort_expression(sort))
        with self.assertRaises(AppError) as ctx:
            answers_repo.sort_expression("random")
        self.assertEqual(ctx.exception.status_code, 422)


# ============================================================ 错误结构
class ErrorEnvelopeTests(unittest.TestCase):
    """所有错误都必须是 {"error": {"code", "message", "details"}}。"""

    def assert_envelope(self, error: AppError, status_code: int, code: str) -> None:
        self.assertEqual(error.status_code, status_code)
        self.assertEqual(error.code, code)
        payload = error.to_payload()
        self.assertEqual(set(payload), {"error"})
        self.assertEqual(set(payload["error"]), {"code", "message", "details"})
        self.assertEqual(payload["error"]["code"], code)
        self.assertTrue(payload["error"]["message"], "错误提示不能为空")

    def test_error_helpers_produce_expected_envelopes(self) -> None:
        self.assert_envelope(unauthorized(), 401, "unauthorized")
        self.assert_envelope(forbidden("需要管理员权限"), 403, "forbidden")
        self.assert_envelope(not_found("问题不存在或已被删除"), 404, "not_found")
        self.assert_envelope(conflict("邮箱已被注册"), 409, "conflict")
        self.assert_envelope(validation_failed("参数不合法"), 422, "validation_error")
        self.assert_envelope(bad_request("当前密码不正确", code="invalid_password"), 400, "invalid_password")

    def test_unauthorized_sets_www_authenticate_header(self) -> None:
        self.assertEqual(unauthorized().headers, {"WWW-Authenticate": "Bearer"})

    def test_validation_failed_keeps_details(self) -> None:
        details = [{"field": "page", "message": "最大值为 100"}]
        error = validation_failed("请求参数校验失败", details=details)
        self.assertEqual(error.to_payload()["error"]["details"], details)


# ============================================================ 分页结构
class PaginationContractTests(unittest.TestCase):
    def test_page_math(self) -> None:
        page = Page.build(["a", "b"], total=137, page=1, page_size=20)
        self.assertEqual(page.total, 137)
        self.assertEqual(page.pages, 7)
        self.assertFalse(page.has_prev)
        self.assertTrue(page.has_next)

    def test_last_page_has_no_next(self) -> None:
        page = Page.build(["x"], total=137, page=7, page_size=20)
        self.assertTrue(page.has_prev)
        self.assertFalse(page.has_next)

    def test_empty_page(self) -> None:
        page = Page.empty(page=1, page_size=20)
        self.assertEqual(page.items, [])
        self.assertEqual(page.pages, 0)
        self.assertFalse(page.has_next)
        self.assertFalse(page.has_prev)

    def test_page_serializes_expected_keys(self) -> None:
        page = Page.build([], total=0, page=1, page_size=20)
        self.assertEqual(
            set(page.model_dump()),
            {"items", "total", "page", "page_size", "pages", "has_prev", "has_next"},
        )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
