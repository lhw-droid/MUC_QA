"""测试基础设施。

两种运行方式，共用同一套测试用例：

1. 默认（推荐，任何环境都能跑）
   MUC_QA_TEST_TRANSPORT=asgi
   在进程内按 ASGI 协议直接调用应用，不需要网络 socket；
   依然走完整的中间件 / 路由 / 依赖 / 校验 / 异常处理 / 真实 SQLite 落盘，
   并真实执行应用的 lifespan。

2. 真实 HTTP（本机、CI 均可）
   MUC_QA_TEST_TRANSPORT=http
   用 uvicorn 子进程启动服务，再用标准库 urllib 发真实 HTTP 请求，
   额外覆盖 uvicorn 与 socket 层。

测试不依赖 requests / httpx / pytest，只用标准库，
因此在只有 fastapi + uvicorn + pydantic 的环境里也能直接运行。
"""

from __future__ import annotations

import atexit
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple

BACKEND_DIR = Path(__file__).resolve().parents[1]
# 测试产物统一放在 backend/.test-tmp 下，便于清理，也避免写入系统临时目录
TEMP_ROOT = BACKEND_DIR / ".test-tmp"

TEST_SECRET_KEY = "test-secret-key-used-only-by-automated-tests"
STARTUP_TIMEOUT_SECONDS = 60.0
DEFAULT_PASSWORD = "Test12345"
API_PREFIX = "/api/v1"
TRANSPORT_MODE = os.environ.get("MUC_QA_TEST_TRANSPORT", "asgi").strip().lower()


MAX_GENERATED_NAME_LENGTH = 20


def unique_name(prefix: str) -> str:
    """生成唯一名称；长度控制在 20 字符内，以兼容用户名长度限制。"""
    safe = "".join(char for char in prefix.lower() if char.isalnum() or char == "_") or "user"
    digest = uuid.uuid4().hex[:8]
    limit = MAX_GENERATED_NAME_LENGTH - len(digest) - 1
    return f"{safe[:limit]}_{digest}"


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def make_run_dir() -> Path:
    TEMP_ROOT.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="run_", dir=str(TEMP_ROOT)))


@dataclass
class ApiResponse:
    """包装后的 HTTP 响应。"""

    status: int
    body: Any
    headers: Dict[str, str] = field(default_factory=dict)
    url: str = ""

    def header(self, name: str) -> Optional[str]:
        return self.headers.get(name.lower())

    def __repr__(self) -> str:  # pragma: no cover - 调试用
        return f"ApiResponse(status={self.status}, body={self.body!r})"


# --------------------------------------------------------------------- 传输层
class HttpTransport:
    """真实 HTTP 传输层（需要 uvicorn 子进程 + 本机 socket）。"""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def request(
        self,
        method: str,
        path_with_query: str,
        *,
        body: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Dict[str, str], bytes]:
        request = urllib.request.Request(
            f"{self.base_url}{path_with_query}",
            data=body,
            headers=headers or {},
            method=method.upper(),
        )
        try:
            with urllib.request.urlopen(request, timeout=30.0) as response:
                return (
                    int(response.status),
                    {key.lower(): value for key, value in response.headers.items()},
                    response.read(),
                )
        except urllib.error.HTTPError as exc:
            return (
                int(exc.code),
                {key.lower(): value for key, value in (exc.headers or {}).items()},
                exc.read(),
            )


class AsgiTransportAdapter:
    """把 tests/asgi_client.AsgiTransport 适配成统一接口。"""

    def __init__(self, app: Any) -> None:
        from tests.asgi_client import AsgiTransport

        self._transport = AsgiTransport(app)

    def request(
        self,
        method: str,
        path_with_query: str,
        *,
        body: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Dict[str, str], bytes]:
        return self._transport.request(method, path_with_query, body=body, headers=headers or {})

    def shutdown(self) -> None:
        self._transport.shutdown()


class TestServer:
    """被测目标：进程内 ASGI 应用，或独立 uvicorn 进程。"""

    _instance: Optional["TestServer"] = None

    def __init__(self) -> None:
        self.mode = TRANSPORT_MODE
        self.run_dir = make_run_dir()
        self.database_path = self.run_dir / "test.db"
        self.log_path = self.run_dir / "server.log"
        self.process: Optional[subprocess.Popen] = None
        self.log_handle = None
        self.transport: Any = None
        self.base_url = ""
        self.api_prefix = API_PREFIX

        if self.mode == "http":
            self.port = free_port()
            self.base_url = f"http://127.0.0.1:{self.port}"

    # ------------------------------------------------------------ 环境变量
    def environment(self) -> Dict[str, str]:
        env = os.environ.copy()
        env.update(
            {
                "MUC_QA_ENV": "test",
                "MUC_QA_DEBUG": "false",
                "MUC_QA_SECRET_KEY": TEST_SECRET_KEY,
                "MUC_QA_DATABASE_URL": f"sqlite:///{self.database_path.as_posix()}",
                "MUC_QA_ACCESS_TOKEN_EXPIRE_MINUTES": "60",
                "MUC_QA_DEFAULT_PAGE_SIZE": "20",
                "MUC_QA_MAX_PAGE_SIZE": "100",
                "MUC_QA_CORS_ORIGINS": "http://localhost:5173",
                "MUC_QA_SEED_DEMO_DATA": "false",
                "MUC_QA_RELOAD": "false",
                "PYTHONIOENCODING": "utf-8",
                "PYTHONUTF8": "1",
            }
        )
        # 移除可能从外部继承的配置，确保走代码默认值
        for key in (
            "MUC_QA_CORS_ORIGIN_REGEX",
            "MUC_QA_BOOTSTRAP_ADMIN_USERNAME",
            "MUC_QA_BOOTSTRAP_ADMIN_PASSWORD",
            "MUC_QA_BOOTSTRAP_ADMIN_EMAIL",
            "MUC_QA_API_PREFIX",
        ):
            env.pop(key, None)
        return env

    # ------------------------------------------------------------ 启动
    @classmethod
    def instance(cls) -> "TestServer":
        if cls._instance is None:
            server = cls()
            server.start()
            atexit.register(server.stop)
            cls._instance = server
        return cls._instance

    def start(self) -> None:
        if self.mode == "http":
            self._start_http_server()
        else:
            self._start_asgi_app()

    def _start_http_server(self) -> None:
        self.log_handle = open(self.log_path, "w", encoding="utf-8")
        self.process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(self.port),
                "--log-level",
                "warning",
            ],
            cwd=str(BACKEND_DIR),
            env=self.environment(),
            stdout=self.log_handle,
            stderr=subprocess.STDOUT,
        )
        self._wait_until_ready()

    def _start_asgi_app(self) -> None:
        # 必须在导入应用之前设置环境变量，因为配置在导入时读取
        os.environ.update(self.environment())
        if str(BACKEND_DIR) not in sys.path:
            sys.path.insert(0, str(BACKEND_DIR))

        from app.core.config import get_settings, reset_settings_cache

        reset_settings_cache()
        settings = get_settings()
        from app.main import create_app

        app = create_app(settings)
        self.transport = AsgiTransportAdapter(app)

    def _wait_until_ready(self) -> None:
        deadline = time.time() + STARTUP_TIMEOUT_SECONDS
        last_error: Optional[Exception] = None
        probe = HttpTransport(self.base_url)
        while time.time() < deadline:
            if self.process and self.process.poll() is not None:
                raise RuntimeError(
                    f"被测服务启动失败（退出码 {self.process.returncode}）：\n{self.read_log()}"
                )
            try:
                status, _, _ = probe.request("GET", f"{self.api_prefix}/health")
                if status == 200:
                    return
                last_error = RuntimeError(f"health 返回 {status}")
            except Exception as exc:
                last_error = exc
            time.sleep(0.3)
        raise RuntimeError(f"等待被测服务启动超时：{last_error}\n{self.read_log()}")

    def read_log(self) -> str:
        try:
            return self.log_path.read_text(encoding="utf-8", errors="replace")[-6000:]
        except OSError:
            return ""

    # ------------------------------------------------------------ 关闭
    def stop(self) -> None:
        if self.transport is not None:
            try:
                self.transport.shutdown()
            except Exception:  # pragma: no cover
                pass
            self.transport = None
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:  # pragma: no cover
                self.process.kill()
            self.process = None
        if self.log_handle:
            try:
                self.log_handle.close()
            except OSError:  # pragma: no cover
                pass
            self.log_handle = None
        shutil.rmtree(self.run_dir, ignore_errors=True)


class ApiClient:
    """统一风格的接口客户端，路径默认带 /api/v1 前缀。"""

    def __init__(self, transport: Any, *, base_url: str = "", prefix: str = API_PREFIX) -> None:
        self.transport = transport
        self.base_url = base_url
        self.prefix = prefix

    def request(
        self,
        method: str,
        path: str,
        *,
        body: Any = None,
        params: Optional[Dict[str, Any]] = None,
        token: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
        absolute: bool = False,
    ) -> ApiResponse:
        target = path if absolute else f"{self.prefix}{path}"
        if params:
            query = {key: value for key, value in params.items() if value is not None}
            if query:
                target = f"{target}?{urllib.parse.urlencode(query, doseq=True)}"

        request_headers: Dict[str, str] = {"Accept": "application/json"}
        payload_bytes: Optional[bytes] = None
        if body is not None:
            payload_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
            request_headers["Content-Type"] = "application/json; charset=utf-8"
        if token:
            request_headers["Authorization"] = f"Bearer {token}"
        if headers:
            request_headers.update(headers)

        status, response_headers, raw = self.transport.request(
            method.upper(), target, body=payload_bytes, headers=request_headers
        )
        text = raw.decode("utf-8") if raw else ""
        try:
            parsed: Any = json.loads(text) if text else None
        except json.JSONDecodeError:
            parsed = text
        return ApiResponse(status=status, body=parsed, headers=response_headers, url=target)

    def get(self, path: str, **kwargs: Any) -> ApiResponse:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> ApiResponse:
        return self.request("POST", path, **kwargs)

    def put(self, path: str, **kwargs: Any) -> ApiResponse:
        return self.request("PUT", path, **kwargs)

    def patch(self, path: str, **kwargs: Any) -> ApiResponse:
        return self.request("PATCH", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> ApiResponse:
        return self.request("DELETE", path, **kwargs)


class ApiTestCase(unittest.TestCase):
    """所有接口测试的基类。"""

    client: ApiClient
    server: TestServer

    @classmethod
    def setUpClass(cls) -> None:
        cls.server = TestServer.instance()
        cls.client = ApiClient(
            cls.server.transport, base_url=cls.server.base_url, prefix=cls.server.api_prefix
        )

    # ---------------------------------------------------------- 便捷方法
    @staticmethod
    def unique(prefix: str) -> str:
        return unique_name(prefix)

    @classmethod
    def make_user(cls, prefix: str = "user", password: str = DEFAULT_PASSWORD) -> Dict[str, Any]:
        """注册一个随机用户，返回包含 token 的字典。"""
        username = cls.unique(prefix)
        email = f"{username}@example.com"
        response = cls.client.post(
            "/auth/register",
            body={"username": username, "email": email, "password": password},
        )
        assert response.status == 201, f"注册测试用户失败：{response}"
        return {
            "id": int(response.body["user"]["id"]),
            "username": username,
            "email": email,
            "password": password,
            "token": response.body["access_token"],
        }

    @classmethod
    def register_raw(cls, *, username: str, email: str, password: str = DEFAULT_PASSWORD) -> ApiResponse:
        return cls.client.post(
            "/auth/register", body={"username": username, "email": email, "password": password}
        )

    @classmethod
    def make_question(
        cls,
        token: str,
        *,
        title: Optional[str] = None,
        content: str = "这是自动化测试使用的问题正文，内容足够长以便通过校验。",
        category_slug: Optional[str] = "course-study",
        tags: Optional[Iterable[str]] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"title": title or cls.unique("问题标题"), "content": content}
        if category_slug:
            payload["category_slug"] = category_slug
        if tags:
            payload["tags"] = list(tags)
        response = cls.client.post("/questions", body=payload, token=token)
        assert response.status == 201, f"创建测试问题失败：{response}"
        return response.body

    @classmethod
    def make_answer(
        cls, token: str, question_id: int, content: str = "这是自动化测试使用的回答内容。"
    ) -> Dict[str, Any]:
        response = cls.client.post(
            f"/questions/{question_id}/answers", body={"content": content}, token=token
        )
        assert response.status == 201, f"创建测试回答失败：{response}"
        return response.body

    # ---------------------------------------------------------- 断言助手
    def assert_status(self, response: ApiResponse, expected: int, message: str = "") -> None:
        self.assertEqual(
            response.status,
            expected,
            f"{message or '状态码不符合预期'}：期望 {expected}，实际 {response.status}，响应 {response.body}",
        )

    def assert_error_code(self, response: ApiResponse, expected_code: str) -> None:
        self.assertIn("error", response.body or {}, f"响应缺少 error 字段：{response.body}")
        self.assertEqual(response.body["error"]["code"], expected_code, response.body)
