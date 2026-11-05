"""基础可用性测试：健康检查、文档、错误格式、CORS。"""

from __future__ import annotations

from tests.fixture import ApiTestCase, ApiResponse

CORE_PATHS = [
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
    "/api/v1/questions/{question_id}/accept",
    "/api/v1/questions/{question_id}/like",
    "/api/v1/questions/{question_id}/favorite",
    "/api/v1/answers/{answer_id}",
    "/api/v1/users/{user_id}",
]


class HealthTests(ApiTestCase):
    def test_health_reports_ok_and_sqlite(self) -> None:
        response = self.client.get("/health")
        self.assert_status(response, 200, "健康检查")
        self.assertEqual(response.body["status"], "ok")
        self.assertEqual(response.body["database"]["backend"], "sqlite")
        self.assertTrue(response.body["database"]["ok"])
        self.assertTrue(response.body["database"]["location"].endswith("test.db"))

    def test_root_returns_service_info(self) -> None:
        response = self.client.get("/", absolute=True)
        self.assert_status(response, 200, "服务信息")
        self.assertEqual(response.body["api_prefix"], "/api/v1")
        self.assertTrue(response.body["docs"])

    def test_openapi_document_lists_all_core_endpoints(self) -> None:
        response = self.client.get("/openapi.json", absolute=True)
        self.assert_status(response, 200, "OpenAPI 文档")
        paths = response.body["paths"]
        missing = [path for path in CORE_PATHS if path not in paths]
        self.assertEqual(missing, [], f"OpenAPI 中缺少接口：{missing}")

    def test_swagger_and_redoc_pages_available(self) -> None:
        for path in ("/docs", "/redoc"):
            response = self.client.get(path, absolute=True)
            self.assert_status(response, 200, f"{path} 页面")

    def test_unknown_path_uses_error_envelope(self) -> None:
        response = self.client.get("/not-exists")
        self.assert_status(response, 404, "未知路径")
        self.assert_error_code(response, "http_error")

    def test_query_validation_error_uses_error_envelope(self) -> None:
        response = self.client.get("/questions", params={"page": 0})
        self.assert_status(response, 422, "非法分页参数")
        self.assert_error_code(response, "validation_error")
        self.assertTrue(response.body["error"]["details"])
        self.assertEqual(response.body["error"]["details"][0]["field"], "page")

    def test_categories_are_seeded_with_nine_defaults(self) -> None:
        response = self.client.get("/categories")
        self.assert_status(response, 200, "分类列表")
        slugs = {item["slug"] for item in response.body}
        expected = {
            "course-study",
            "course-selection",
            "exam-prep",
            "campus-life",
            "admin-process",
            "career",
            "clubs",
            "resources",
            "others",
        }
        self.assertTrue(expected.issubset(slugs), f"缺少默认分类：{expected - slugs}")
        self.assertTrue(all("questions_count" in item for item in response.body))


class CorsTests(ApiTestCase):
    def _preflight(self, origin: str) -> ApiResponse:
        return self.client.request(
            "OPTIONS",
            "/questions",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )

    def test_preflight_allows_configured_origin(self) -> None:
        response = self._preflight("http://localhost:5173")
        self.assert_status(response, 200, "CORS 预检")
        self.assertEqual(response.header("access-control-allow-origin"), "http://localhost:5173")

    def test_preflight_allows_localhost_any_port_via_regex(self) -> None:
        response = self._preflight("http://127.0.0.1:5500")
        self.assert_status(response, 200, "CORS 预检（正则放行本机端口）")
        self.assertEqual(response.header("access-control-allow-origin"), "http://127.0.0.1:5500")

    def test_preflight_rejects_foreign_origin(self) -> None:
        response = self._preflight("http://evil.example.com")
        self.assertIsNone(response.header("access-control-allow-origin"))
