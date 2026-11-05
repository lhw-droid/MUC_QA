"""用户相关模型。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.utils import clean_optional_text

NICKNAME_MAX_LENGTH = 30
BIO_MAX_LENGTH = 200
AVATAR_MAX_LENGTH = 500


class UserBrief(BaseModel):
    """出现在问题 / 回答中的作者信息。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    nickname: Optional[str] = None
    avatar_url: Optional[str] = None


class UserPublic(UserBrief):
    """公开的用户资料。"""

    bio: Optional[str] = None
    role: str = "student"
    created_at: Optional[datetime] = None


class UserProfile(UserPublic):
    """用户主页，附带统计信息。"""

    questions_count: int = 0
    answers_count: int = 0
    likes_received: int = 0
    favorites_count: int = 0


class UserMe(UserPublic):
    """当前登录用户（包含邮箱等隐私字段）。"""

    email: str
    is_active: bool = True
    questions_count: int = 0
    answers_count: int = 0
    favorites_count: int = 0


class UserUpdateRequest(BaseModel):
    """更新个人资料，未传的字段保持不变。"""

    nickname: Optional[str] = Field(default=None, max_length=NICKNAME_MAX_LENGTH)
    bio: Optional[str] = Field(default=None, max_length=BIO_MAX_LENGTH)
    avatar_url: Optional[str] = Field(default=None, max_length=AVATAR_MAX_LENGTH)

    @field_validator("nickname", "bio", "avatar_url", mode="before")
    @classmethod
    def _clean(cls, value: Any) -> Any:
        if value is None:
            return None
        return clean_optional_text(str(value))

    @field_validator("nickname")
    @classmethod
    def _check_nickname(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and len(value) < 2:
            raise ValueError("昵称至少 2 个字符")
        return value

    @field_validator("avatar_url")
    @classmethod
    def _check_avatar(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        if not value.startswith(("http://", "https://")):
            raise ValueError("头像地址需要以 http:// 或 https:// 开头")
        return value


def user_me_from_row(row: Dict[str, Any], stats: Optional[Dict[str, Any]] = None) -> UserMe:
    """把 users 表的一行加上统计数据转成 UserMe。"""
    stats = stats or {}
    return UserMe(
        id=int(row["id"]),
        username=row["username"],
        nickname=row.get("nickname"),
        avatar_url=row.get("avatar_url"),
        bio=row.get("bio"),
        role=row.get("role", "student"),
        created_at=row.get("created_at"),
        email=row["email"],
        is_active=bool(row.get("is_active", 1)),
        questions_count=int(stats.get("questions_count", 0)),
        answers_count=int(stats.get("answers_count", 0)),
        favorites_count=int(stats.get("favorites_count", 0)),
    )


def user_profile_from_row(row: Dict[str, Any], stats: Optional[Dict[str, Any]] = None) -> UserProfile:
    """把 users 表的一行加上统计数据转成 UserProfile。"""
    stats = stats or {}
    return UserProfile(
        id=int(row["id"]),
        username=row["username"],
        nickname=row.get("nickname"),
        avatar_url=row.get("avatar_url"),
        bio=row.get("bio"),
        role=row.get("role", "student"),
        created_at=row.get("created_at"),
        questions_count=int(stats.get("questions_count", 0)),
        answers_count=int(stats.get("answers_count", 0)),
        likes_received=int(stats.get("likes_received", 0)),
        favorites_count=int(stats.get("favorites_count", 0)),
    )
