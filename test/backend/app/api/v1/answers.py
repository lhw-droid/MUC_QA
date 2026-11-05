"""回答相关接口。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Path, Response, status

from app.api.deps import CurrentUserDep, OptionalUserDep, SessionDep
from app.schemas.answer import AnswerDetail, AnswerUpdateRequest
from app.schemas.common import ERROR_RESPONSES, FavoriteStateResponse, LikeStateResponse
from app.services import answer_service

router = APIRouter(prefix="/answers", tags=["回答"])


@router.get(
    "/{answer_id}",
    response_model=AnswerDetail,
    summary="回答详情",
    description="登录后额外返回 is_liked。",
    responses=ERROR_RESPONSES,
)
def read_answer(
    session: SessionDep,
    viewer: OptionalUserDep,
    answer_id: Annotated[int, Path(ge=1)],
) -> AnswerDetail:
    return answer_service.get_detail(session, answer_id, viewer)


@router.patch(
    "/{answer_id}",
    response_model=AnswerDetail,
    summary="修改回答",
    description="仅回答作者本人或管理员可操作。",
    responses=ERROR_RESPONSES,
)
def update_answer(
    payload: AnswerUpdateRequest,
    user: CurrentUserDep,
    session: SessionDep,
    answer_id: Annotated[int, Path(ge=1)],
) -> AnswerDetail:
    return answer_service.update(session, user, answer_id, payload)


@router.delete(
    "/{answer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="删除回答",
    description="仅回答作者本人或管理员可操作；会同步修正问题的回答数与采纳状态。",
    responses=ERROR_RESPONSES,
)
def delete_answer(
    user: CurrentUserDep,
    session: SessionDep,
    answer_id: Annotated[int, Path(ge=1)],
) -> Response:
    answer_service.delete(session, user, answer_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put(
    "/{answer_id}/like",
    response_model=LikeStateResponse,
    summary="点赞回答（幂等）",
    responses=ERROR_RESPONSES,
)
def like_answer(
    user: CurrentUserDep,
    session: SessionDep,
    answer_id: Annotated[int, Path(ge=1)],
) -> LikeStateResponse:
    return answer_service.like(session, user, answer_id)


@router.delete(
    "/{answer_id}/like",
    response_model=LikeStateResponse,
    summary="取消点赞回答（幂等）",
    responses=ERROR_RESPONSES,
)
def unlike_answer(
    user: CurrentUserDep,
    session: SessionDep,
    answer_id: Annotated[int, Path(ge=1)],
) -> LikeStateResponse:
    return answer_service.unlike(session, user, answer_id)


@router.put(
    "/{answer_id}/favorite",
    response_model=FavoriteStateResponse,
    summary="收藏回答（幂等）",
    responses=ERROR_RESPONSES,
)
def favorite_answer(
    user: CurrentUserDep,
    session: SessionDep,
    answer_id: Annotated[int, Path(ge=1)],
) -> FavoriteStateResponse:
    return answer_service.favorite(session, user, answer_id)


@router.delete(
    "/{answer_id}/favorite",
    response_model=FavoriteStateResponse,
    summary="取消收藏回答（幂等）",
    responses=ERROR_RESPONSES,
)
def unfavorite_answer(
    user: CurrentUserDep,
    session: SessionDep,
    answer_id: Annotated[int, Path(ge=1)],
) -> FavoriteStateResponse:
    return answer_service.unfavorite(session, user, answer_id)
