"""分页工具。

列表接口统一返回 Page[T] 结构：

    {"items": [...], "total": 137, "page": 1, "page_size": 20,
     "pages": 7, "has_prev": false, "has_next": true}
"""

from __future__ import annotations

from math import ceil
from typing import Generic, List, Optional, Sequence, TypeVar

from fastapi import Query
from pydantic import BaseModel, ConfigDict

from app.core.config import get_settings
from app.core.errors import validation_failed

T = TypeVar("T")

ABSOLUTE_MAX_PAGE_SIZE = 200


class Page(BaseModel, Generic[T]):
    """通用分页响应。"""

    model_config = ConfigDict(from_attributes=False)

    items: List[T]
    total: int
    page: int
    page_size: int
    pages: int
    has_prev: bool
    has_next: bool

    @classmethod
    def build(cls, items: Sequence[T], total: int, page: int, page_size: int) -> "Page[T]":
        pages = ceil(total / page_size) if page_size and total > 0 else 0
        return cls(
            items=list(items),
            total=total,
            page=page,
            page_size=page_size,
            pages=pages,
            has_prev=page > 1,
            has_next=page * page_size < total,
        )

    @classmethod
    def empty(cls, page: int = 1, page_size: int = 20) -> "Page[T]":
        return cls.build([], 0, page, page_size)


class PageParams:
    """分页查询参数依赖：page / page_size，并按配置校验上限。"""

    def __init__(
        self,
        page: int = Query(1, ge=1, description="页码，从 1 开始"),
        page_size: Optional[int] = Query(
            None,
            ge=1,
            le=ABSOLUTE_MAX_PAGE_SIZE,
            description="每页数量，不传则使用 MUC_QA_DEFAULT_PAGE_SIZE",
        ),
    ) -> None:
        settings = get_settings()
        resolved = settings.default_page_size if page_size is None else page_size
        if resolved > settings.max_page_size:
            raise validation_failed(
                f"page_size 不能超过 {settings.max_page_size}",
                details=[{"field": "page_size", "message": f"最大值为 {settings.max_page_size}"}],
            )
        self.page = page
        self.page_size = resolved

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size
