"""分类与标签模型。"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict


class CategoryOut(BaseModel):
    """问题分类。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    description: Optional[str] = None
    sort_order: int = 0
    questions_count: int = 0


class TagOut(BaseModel):
    """标签及其使用次数。"""

    name: str
    questions_count: int = 0
