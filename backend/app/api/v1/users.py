"""用户公开主页相关接口。"""

from __future__ import annotations

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Path, Query

from app.api.deps import SessionDep
from app.core.errors import not_found
from app.core.pagination import Page, PageParams
from app.repositories import answers as answers_repo
from app.repositories import users as users_repo
from app.schemas.answer import AnswerBrief
from app.schemas.common import ERROR_RESPONSES
from app.schemas.question import QuestionBrief
from app.schemas.user import UserProfile, user_profile_from_row
from app.services import question_service

router = APIRouter(prefix="/users", tags=["用户"])


@router.get(
    "/{user_id}",
    response_model=UserProfile,
    summary="查看用户主页",
    description="返回公开资料与统计信息（提问数、回答数、获得点赞数、收藏数）。",
    responses=ERROR_RESPONSES,
)
def read_user(
    session: SessionDep,
    user_id: Annotated[int, Path(ge=1, description="用户 ID")],
) -> UserProfile:
    row = users_repo.get_by_id(session, user_id)
    if row is None:
        raise not_found("用户不存在")
    return user_profile_from_row(row, users_repo.stats(session, user_id))


@router.get(
    "/{user_id}/questions",
    response_model=Page[QuestionBrief],
    summary="查看某用户发布的问题",
    responses=ERROR_RESPONSES,
)
def list_user_questions(
    session: SessionDep,
    params: Annotated[PageParams, Depends()],
    user_id: Annotated[int, Path(ge=1)],
    sort: str = Query("newest", description="newest / oldest / updated / hottest / most_answers"),
) -> Page[QuestionBrief]:
    if users_repo.get_by_id(session, user_id) is None:
        raise not_found("用户不存在")
    return question_service.list_questions(
        session, author_id=user_id, sort=sort, page=params.page, page_size=params.page_size
    )


@router.get(
    "/{user_id}/answers",
    response_model=Page[AnswerBrief],
    summary="查看某用户发布的回答",
    responses=ERROR_RESPONSES,
)
def list_user_answers(
    session: SessionDep,
    params: Annotated[PageParams, Depends()],
    user_id: Annotated[int, Path(ge=1)],
) -> Page[AnswerBrief]:
    if users_repo.get_by_id(session, user_id) is None:
        raise not_found("用户不存在")
    rows, total = answers_repo.list_by_author(
        session, user_id, limit=params.page_size, offset=params.offset
    )
    return Page.build(
        [AnswerBrief.from_row(row) for row in rows], total, params.page, params.page_size
    )
