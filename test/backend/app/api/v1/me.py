"""当前登录用户的个人数据接口。"""

from __future__ import annotations

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentUserDep, SessionDep
from app.core.pagination import Page, PageParams
from app.schemas.common import ERROR_RESPONSES
from app.schemas.favorite import FavoriteItem
from app.services import favorite_service

router = APIRouter(prefix="/me", tags=["我的"])


@router.get(
    "/favorites",
    response_model=Page[FavoriteItem],
    summary="我的收藏",
    description="target_type 可选 question / answer / all，默认返回全部。",
    responses=ERROR_RESPONSES,
)
def list_my_favorites(
    user: CurrentUserDep,
    session: SessionDep,
    params: Annotated[PageParams, Depends()],
    target_type: Optional[str] = Query(
        None, description="question / answer / all（不传相当于 all）"
    ),
) -> Page[FavoriteItem]:
    scope = None if target_type in (None, "", "all") else target_type
    return favorite_service.list_mine(
        session,
        user,
        target_type=scope,
        page=params.page,
        page_size=params.page_size,
    )
