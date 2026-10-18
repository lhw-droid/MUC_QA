"""搜索接口。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import SessionDep
from app.core.pagination import PageParams
from app.schemas.common import ERROR_RESPONSES
from app.schemas.search import SearchResponse
from app.services import search_service

router = APIRouter(tags=["搜索"])


@router.get(
    "/search",
    response_model=SearchResponse,
    summary="搜索问题与回答",
    description="type 可选 all（默认）/ question / answer；问题匹配标题与正文，回答匹配正文。",
    responses=ERROR_RESPONSES,
)
def search(
    session: SessionDep,
    params: Annotated[PageParams, Depends()],
    q: str = Query(..., min_length=1, max_length=100, description="关键词"),
    type: str = Query("all", description="all / question / answer"),
) -> SearchResponse:
    return search_service.search(
        session, keyword=q, target_type=type, page=params.page, page_size=params.page_size
    )
