"""分类与标签接口。"""

from __future__ import annotations

from typing import Annotated, List

from fastapi import APIRouter, Query

from app.api.deps import SessionDep
from app.repositories import categories as categories_repo
from app.repositories import questions as questions_repo
from app.schemas.category import CategoryOut, TagOut

router = APIRouter(tags=["分类"])


@router.get(
    "/categories",
    response_model=List[CategoryOut],
    summary="分类列表",
    description="返回全部分类及每个分类下的问题数量，供前端筛选器使用。",
)
def list_categories(session: SessionDep) -> List[CategoryOut]:
    return [CategoryOut(**row) for row in categories_repo.list_all(session)]


@router.get(
    "/tags",
    response_model=List[TagOut],
    summary="热门标签",
    description="按使用次数倒序返回标签，可用于首页标签云。",
)
def list_tags(
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=50, description="返回数量上限")] = 20,
) -> List[TagOut]:
    return [TagOut(**row) for row in questions_repo.popular_tags(session, limit=limit)]
