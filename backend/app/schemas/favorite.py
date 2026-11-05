"""收藏模型。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.core.utils import content_preview


class FavoriteItem(BaseModel):
    """我的收藏列表项。

    target_type=question 时，target_id 是问题 ID；
    target_type=answer 时，target_id 是回答 ID，title 为所属问题标题。
    """

    model_config = ConfigDict(from_attributes=True)

    favorite_id: int
    target_type: str
    target_id: int
    title: str
    content_preview: str
    question_id: Optional[int] = None
    author_username: Optional[str] = None
    author_nickname: Optional[str] = None
    created_at: Optional[datetime] = Field(default=None, description="收藏时间")

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "FavoriteItem":
        return cls(
            favorite_id=int(row["favorite_id"]),
            target_type=row["target_type"],
            target_id=int(row["target_id"]),
            title=row.get("title") or "",
            content_preview=content_preview(row.get("content")),
            question_id=int(row["question_id"]) if row.get("question_id") is not None else None,
            author_username=row.get("author_username"),
            author_nickname=row.get("author_nickname"),
            created_at=row.get("favorited_at"),
        )
