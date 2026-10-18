"""通用响应模型。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    code: str = Field(description="业务错误码，例如 not_found / forbidden")
    message: str = Field(description="面向用户的中文提示")
    details: Optional[Any] = Field(default=None, description="补充信息，如字段校验错误列表")


class ErrorResponse(BaseModel):
    """所有接口的统一错误结构。"""

    error: ErrorBody


class MessageResponse(BaseModel):
    message: str


class LikeStateResponse(BaseModel):
    """点赞 / 取消点赞后的状态。"""

    liked: bool
    likes_count: int


class FavoriteStateResponse(BaseModel):
    """收藏 / 取消收藏后的状态。"""

    favorited: bool
    favorites_count: int


class FieldError(BaseModel):
    field: str
    message: str


class ValidationErrorResponse(BaseModel):
    error: ErrorBody
    example: Optional[List[FieldError]] = None

# 供 FastAPI 文档展示的统一错误响应说明
ERROR_RESPONSES: Dict[int, Dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "未登录或登录状态失效"},
    403: {"model": ErrorResponse, "description": "没有操作权限"},
    404: {"model": ErrorResponse, "description": "资源不存在"},
    409: {"model": ErrorResponse, "description": "数据已存在或状态冲突"},
    422: {"model": ErrorResponse, "description": "参数校验失败"},
}
