"""回答相关模型。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.utils import content_preview
from app.schemas.user import UserBrief

ANSWER_MIN_LENGTH = 2
ANSWER_MAX_LENGTH = 5000


def _author_from_row(row: Dict[str, Any]) -> UserBrief:
    return UserBrief(
        id=int(row["author_id"]),
        username=row.get("author_username") or "",
        nickname=row.get("author_nickname"),
        avatar_url=row.get("author_avatar_url"),
    )


class AnswerCreateRequest(BaseModel):
    """发布回答。"""

    content: str = Field(min_length=ANSWER_MIN_LENGTH, max_length=ANSWER_MAX_LENGTH)

    @field_validator("content")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("回答内容不能为空")
        return text


class AnswerUpdateRequest(BaseModel):
    """修改回答。"""

    content: str = Field(min_length=ANSWER_MIN_LENGTH, max_length=ANSWER_MAX_LENGTH)

    @field_validator("content")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("回答内容不能为空")
        return text


class AnswerBrief(BaseModel):
    """回答列表项。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int
    content_preview: str
    author: UserBrief
    likes_count: int = 0
    is_accepted: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "AnswerBrief":
        return cls(
            id=int(row["id"]),
            question_id=int(row["question_id"]),
            content_preview=content_preview(row.get("content")),
            author=_author_from_row(row),
            likes_count=int(row.get("likes_count") or 0),
            is_accepted=bool(row.get("is_accepted")),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )


class AnswerDetail(BaseModel):
    """回答详情。is_liked 仅在登录时返回。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int
    content: str
    author: UserBrief
    likes_count: int = 0
    is_accepted: bool = False
    is_liked: Optional[bool] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @classmethod
    def from_row(cls, row: Dict[str, Any], *, is_liked: Optional[bool] = None) -> "AnswerDetail":
        return cls(
            id=int(row["id"]),
            question_id=int(row["question_id"]),
            content=row["content"],
            author=_author_from_row(row),
            likes_count=int(row.get("likes_count") or 0),
            is_accepted=bool(row.get("is_accepted")),
            is_liked=is_liked,
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )


class AnswerListResponse(BaseModel):
    """某个问题下的回答列表（含问题摘要，方便前端一次渲染）。"""

    question_id: int
    question_title: str
    items: List[AnswerBrief]
    total: int
    page: int
    page_size: int
    pages: int
    has_prev: bool
    has_next: bool
    accepted_answer_id: Optional[int] = None

    @staticmethod
    def build(
        *,
        question_id: int,
        question_title: str,
        items: Sequence[AnswerBrief],
        total: int,
        page: int,
        page_size: int,
        accepted_answer_id: Optional[int],
    ) -> "AnswerListResponse":
        from math import ceil

        pages = ceil(total / page_size) if page_size and total > 0 else 0
        return AnswerListResponse(
            question_id=question_id,
            question_title=question_title,
            items=list(items),
            total=total,
            page=page,
            page_size=page_size,
            pages=pages,
            has_prev=page > 1,
            has_next=page * page_size < total,
            accepted_answer_id=accepted_answer_id,
        )
