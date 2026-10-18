"""在进程内驱动 ASGI 应用的测试传输层。

为什么需要它：某些受限环境（沙箱 / 内网策略）禁止向 127.0.0.1 发起连接，
此时「启动 uvicorn 再用 HTTP 访问」的方式会失败。本模块直接在同一个进程里
按 ASGI 协议调用应用，因此不依赖任何网络 socket，但仍然完整经过：

    中间件（含 CORS） -> 路由 -> 依赖注入 -> 参数校验 -> 业务逻辑
    -> 异常处理器 -> 数据库（真实 SQLite 文件，真实落盘）

同时也真实执行应用的 lifespan（建表、迁移、种子数据、关闭连接）。

需要走真实 HTTP / uvicorn 时，把环境变量 MUC_QA_TEST_TRANSPORT 设为 http 即可
（见 tests/fixture.py）。
"""

from __future__ import annotations

import asyncio
import threading
import urllib.parse
from typing import Any, Dict, Optional, Tuple


class AsgiTransportError(RuntimeError):
    """驱动 ASGI 应用时发生的错误。"""


class AsgiTransport:
    """在后台事件循环中运行 ASGI 应用，并按请求返回响应。"""

    def __init__(self, app: Any, *, request_timeout: float = 60.0) -> None:
        self.app = app
        self.request_timeout = request_timeout
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run_loop, name="asgi-test-loop", daemon=True)
        self._thread.start()
        self._lifespan_task: Optional[asyncio.Future] = None
        self._lifespan_queue: Optional[asyncio.Queue] = None
        self._start_lifespan()

    # ------------------------------------------------------------ 事件循环
    def _run_loop(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    def submit(self, coroutine: Any) -> Any:
        future = asyncio.run_coroutine_threadsafe(coroutine, self._loop)
        return future.result(timeout=self.request_timeout)

    # ------------------------------------------------------------ lifespan
    def _start_lifespan(self) -> None:
        self.submit(self._lifespan())

    async def _lifespan(self) -> None:
        receive_queue: asyncio.Queue = asyncio.Queue()
        await receive_queue.put({"type": "lifespan.startup"})
        startup_done = asyncio.Event()
        failure: Dict[str, Any] = {}

        async def receive() -> Dict[str, Any]:
            return await receive_queue.get()

        async def send(message: Dict[str, Any]) -> None:
            if message["type"] == "lifespan.startup.complete":
                startup_done.set()
            elif message["type"] == "lifespan.startup.failed":
                failure["message"] = message.get("message") or "应用启动失败"
                startup_done.set()

        scope = {
            "type": "lifespan",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "state": {},
        }
        lifespan_task = asyncio.ensure_future(self.app(scope, receive, send))
        completer = asyncio.ensure_future(startup_done.wait())
        done, _ = await asyncio.wait(
            {lifespan_task, completer}, return_when=asyncio.FIRST_COMPLETED
        )

        if lifespan_task in done:
            exception = lifespan_task.exception()
            if exception is not None:
                raise AsgiTransportError(f"应用启动失败：{exception!r}") from exception

        if failure:
            raise AsgiTransportError(failure["message"])

        self._lifespan_task = lifespan_task
        self._lifespan_queue = receive_queue

    def shutdown(self) -> None:
        """触发 lifespan 关闭流程并停止事件循环。"""
        try:
            if self._lifespan_queue is not None and self._lifespan_task is not None:
                future = asyncio.run_coroutine_threadsafe(
                    self._lifespan_queue.put({"type": "lifespan.shutdown"}), self._loop
                )
                future.result(timeout=10)
        except Exception:  # pragma: no cover - 关闭阶段不阻塞测试结果
            pass
        finally:
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join(timeout=10)

    # ------------------------------------------------------------ 请求
    def request(
        self,
        method: str,
        path_with_query: str,
        *,
        body: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Dict[str, str], bytes]:
        return self.submit(self._http(method, path_with_query, body, headers or {}))

    async def _http(
        self,
        method: str,
        path_with_query: str,
        body: Optional[bytes],
        headers: Dict[str, str],
    ) -> Tuple[int, Dict[str, str], bytes]:
        raw_path, _, query = path_with_query.partition("?")
        decoded_path = urllib.parse.unquote(raw_path)

        sent = False

        async def receive() -> Dict[str, Any]:
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body or b"", "more_body": False}
            return {"type": "http.disconnect"}

        status_holder: Dict[str, Any] = {}
        response_body = bytearray()

        async def send(message: Dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                status_holder["status"] = int(message["status"])
                status_holder["headers"] = message.get("headers", [])
            elif message["type"] == "http.response.body":
                response_body.extend(message.get("body", b""))

        scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": method.upper(),
            "scheme": "http",
            "path": decoded_path,
            "raw_path": raw_path.encode("utf-8"),
            "query_string": query.encode("utf-8"),
            "root_path": "",
            "headers": [
                (str(key).lower().encode("latin-1"), str(value).encode("latin-1"))
                for key, value in headers.items()
            ],
            "client": ("127.0.0.1", 54321),
            "server": ("testserver", 80),
            "state": {},
        }

        await self.app(scope, receive, send)

        response_headers = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in status_holder.get("headers", [])
        }
        return status_holder.get("status", 500), response_headers, bytes(response_body)
