"""统一异常与错误响应格式。

所有业务异常都使用 AppError，最终由 main.py 中的异常处理器统一输出为：

    {"error": {"code": "not_found", "message": "问题不存在", "details": null}}
"""

from __future__ import annotations

from typing import Any, Mapping, Optional


class AppError(Exception):
    """带 HTTP 状态码与业务错误码的应用异常。"""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Any = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        self.headers = dict(headers) if headers else None

    def to_payload(self) -> dict:
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}

    def __repr__(self) -> str:  # pragma: no cover - 调试用
        return f"AppError(status_code={self.status_code}, code={self.code!r}, message={self.message!r})"


def bad_request(message: str = "请求参数有误", code: str = "bad_request", details: Any = None) -> AppError:
    return AppError(400, code, message, details)


def validation_failed(message: str = "请求参数校验失败", details: Any = None) -> AppError:
    return AppError(422, "validation_error", message, details)


def unauthorized(message: str = "未登录或登录状态已失效") -> AppError:
    return AppError(401, "unauthorized", message, headers={"WWW-Authenticate": "Bearer"})


def forbidden(message: str = "没有权限执行该操作", code: str = "forbidden") -> AppError:
    return AppError(403, code, message)


def not_found(message: str = "资源不存在", code: str = "not_found") -> AppError:
    return AppError(404, code, message)


def conflict(message: str = "数据已存在或状态冲突", code: str = "conflict", details: Any = None) -> AppError:
    return AppError(409, code, message, details)
