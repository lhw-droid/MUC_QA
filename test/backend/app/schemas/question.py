"""问题相关模型。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.utils import content_preview, normalize_tags
from app.schemas.category import CategoryOut
from app.schemas.user import UserBrief

TITLE_MIN_LENGTH = 4
TITLE_MAX_LENGTH = 100
CONTENT_MIN_LENGTH = 5
CONTENT_MAX_LENGTH = 5000
MAX_TAGS = 5


def _author_from_row(row: Dict[str, Any]) -> UserBrief:
    return UserBrief(
        id=int(row["author_id"]),
        username=row.get("author_username") or "",
        nickname=row.get("author_nickname"),
        avatar_url=row.get("author_avatar_url"),
    )


def _category_from_row(row: Dict[str, Any]) -> Optional[CategoryOut]:
    if row.get("category_id") is None:
        return None
    return CategoryOut(
        id=int(row["category_id"]),
        slug=row.get("category_slug") or "",
        name=row.get("category_name") or "",
        description=row.get("category_description"),
        sort_order=int(row.get("category_sort_order") or 0),
    )


class QuestionCreateRequest(BaseModel):
    """发布问题。category_id 与 category_slug 二选一。"""

    title: str = Field(min_length=TITLE_MIN_LENGTH, max_length=TITLE_MAX_LENGTH)
    content: str = Field(min_length=CONTENT_MIN_LENGTH, max_length=CONTENT_MAX_LENGTH)
    category_id: Optional[int] = Field(default=None, ge=1)
    category_slug: Optional[str] = Field(default=None, max_length=50)
    tags: List[str] = Field(default_factory=list, max_length=MAX_TAGS)

    @field_validator("title", "content")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("内容不能为空")
        return text

    @field_validator("tags")
    @classmethod
    def _check_tags(cls, value: Sequence[str]) -> List[str]:
        return normalize_tags(value)


class QuestionUpdateRequest(BaseModel):
    """修改问题，未传的字段保持不变。"""

    title: Optional[str] = Field(default=None, min_length=TITLE_MIN_LENGTH, max_length=TITLE_MAX_LENGTH)
    content: Optional[str] = Field(default=None, min_length=CONTENT_MIN_LENGTH, max_length=CONTENT_MAX_LENGTH)
    category_id: Optional[int] = Field(default=None, ge=1)
    category_slug: Optional[str] = Field(default=None, max_length=50)
    tags: Optional[List[str]] = Field(default=None, max_length=MAX_TAGS)

    @field_validator("title", "content")
    @classmethod
    def _strip_text(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        text = value.strip()
        if not text:
            raise ValueError("内容不能为空")
        return text

    @field_validator("tags")
    @classmethod
    def _check_tags(cls, value: Optional[Sequence[str]]) -> Optional[List[str]]:
        if value is None:
            return None
        return normalize_tags(value)


class QuestionBrief(BaseModel):
    """问题列表项。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content_preview: str
    author: UserBrief
    category: Optional[CategoryOut] = None
    tags: List[str] = Field(default_factory=list)
    views_count: int = 0
    answers_count: int = 0
    likes_count: int = 0
    favorites_count: int = 0
    is_solved: bool = False
    accepted_answer_id: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @classmethod
    def from_row(cls, row: Dict[str, Any], tags: Optional[Sequence[str]] = None) -> "QuestionBrief":
        return cls(
            id=int(row["id"]),
            title=row["title"],
            content_preview=content_preview(row.get("content")),
            author=_author_from_row(row),
            category=_category_from_row(row),
            tags=list(tags or []),
            views_count=int(row.get("views_count") or 0),
            answers_count=int(row.get("answers_count") or 0),
            likes_count=int(row.get("likes_count") or 0),
            favorites_count=int(row.get("favorites_count") or 0),
            is_solved=bool(row.get("is_solved")),
            accepted_answer_id=row.get("accepted_answer_id"),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )


class QuestionDetail(BaseModel):
    """问题详情。is_liked / is_favorited 仅在登录时返回。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    author: UserBrief
    category: Optional[CategoryOut] = None
    tags: List[str] = Field(default_factory=list)
    views_count: int = 0
    answers_count: int = 0
    likes_count: int = 0
    favorites_count: int = 0
    is_solved: bool = False
    accepted_answer_id: Optional[int] = None
    is_liked: Optional[bool] = None
    is_favorited: Optional[bool] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @classmethod
    def from_row(
        cls,
        row: Dict[str, Any],
        tags: Optional[Sequence[str]] = None,
        *,
        is_liked: Optional[bool] = None,
        is_favorited: Optional[bool] = None,
    ) -> "QuestionDetail":
        return cls(
            id=int(row["id"]),
            title=row["title"],
            content=row["content"],
            author=_author_from_row(row),
            category=_category_from_row(row),
            tags=list(tags or []),
            views_count=int(row.get("views_count") or 0),
            answers_count=int(row.get("answers_count") or 0),
            likes_count=int(row.get("likes_count") or 0),
            favorites_count=int(row.get("favorites_count") or 0),
            is_solved=bool(row.get("is_solved")),
            accepted_answer_id=row.get("accepted_answer_id"),
            is_liked=is_liked,
            is_favorited=is_favorited,
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )


class AcceptAnswerRequest(BaseModel):
    """采纳回答。"""

    answer_id: int = Field(ge=1, description="要采纳的回答 ID")
