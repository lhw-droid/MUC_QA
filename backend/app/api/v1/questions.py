"""问题相关接口。"""

from __future__ import annotations

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Header, Path, Query, Response, status

from app.api.deps import CurrentUserDep, OptionalUserDep, SessionDep
from app.core.pagination import Page, PageParams
from app.schemas.answer import AnswerCreateRequest, AnswerDetail, AnswerListResponse
from app.schemas.common import ERROR_RESPONSES, FavoriteStateResponse, LikeStateResponse
from app.schemas.question import (
    AcceptAnswerRequest,
    QuestionBrief,
    QuestionCreateRequest,
    QuestionDetail,
    QuestionUpdateRequest,
)
from app.services import answer_service, question_service

router = APIRouter(prefix="/questions", tags=["问题"])

SORT_HELP = "newest（最新）/ oldest（最早）/ updated（最近更新）/ hottest（最热）/ most_answers（回答最多）/ most_views（浏览最多）/ most_likes（点赞最多）"


@router.post(
    "",
    response_model=QuestionDetail,
    status_code=status.HTTP_201_CREATED,
    summary="发布问题",
    description="category_id 与 category_slug 二选一；tags 为标签数组，最多 5 个。需要登录。",
    responses=ERROR_RESPONSES,
)
def create_question(
    payload: QuestionCreateRequest,
    user: CurrentUserDep,
    session: SessionDep,
) -> QuestionDetail:
    return question_service.create(session, user, payload)


@router.get(
    "",
    response_model=Page[QuestionBrief],
    summary="问题列表（搜索 / 分类 / 排序 / 分页）",
    description="所有筛选条件可组合使用；关键词同时匹配标题与正文。",
)
def list_questions(
    session: SessionDep,
    params: Annotated[PageParams, Depends()],
    q: Optional[str] = Query(None, max_length=100, description="关键词"),
    category: Optional[str] = Query(None, max_length=50, description="分类 slug，例如 course-study"),
    category_id: Optional[int] = Query(None, ge=1, description="分类 ID"),
    tag: Optional[str] = Query(None, max_length=20, description="标签名"),
    author_id: Optional[int] = Query(None, ge=1, description="只看某位用户的问题"),
    is_solved: Optional[bool] = Query(None, description="是否只看已解决 / 未解决"),
    only_unanswered: bool = Query(False, description="只看还没有回答的问题"),
    sort: str = Query("newest", description=SORT_HELP),
) -> Page[QuestionBrief]:
    return question_service.list_questions(
        session,
        keyword=q,
        category=category,
        category_id=category_id,
        tag=tag,
        author_id=author_id,
        is_solved=is_solved,
        only_unanswered=only_unanswered,
        sort=sort,
        page=params.page,
        page_size=params.page_size,
    )


@router.get(
    "/{question_id}",
    response_model=QuestionDetail,
    summary="问题详情",
    description="携带设备编号时，同一浏览器 8 小时内只计一次浏览；未携带时每次计数。登录后额外返回 is_liked / is_favorited。",
    responses=ERROR_RESPONSES,
)
def read_question(
    session: SessionDep,
    viewer: OptionalUserDep,
    question_id: Annotated[int, Path(ge=1)],
    device_id: Optional[str] = Header(
        default=None, alias="X-MUC-QA-Device-Id", max_length=128
    ),
) -> QuestionDetail:
    return question_service.get_detail(
        session, question_id, viewer, device_id=device_id
    )

@router.patch(
    "/{question_id}",
    response_model=QuestionDetail,
    summary="修改问题",
    description="仅提问者本人或管理员可操作；未传字段保持不变。",
    responses=ERROR_RESPONSES,
)
def update_question(
    payload: QuestionUpdateRequest,
    user: CurrentUserDep,
    session: SessionDep,
    question_id: Annotated[int, Path(ge=1)],
) -> QuestionDetail:
    return question_service.update(session, user, question_id, payload)


@router.delete(
    "/{question_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="删除问题",
    description="仅提问者本人或管理员可操作；问题下的回答与互动数据会一并删除。",
    responses=ERROR_RESPONSES,
)
def delete_question(
    user: CurrentUserDep,
    session: SessionDep,
    question_id: Annotated[int, Path(ge=1)],
) -> Response:
    question_service.delete(session, user, question_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put(
    "/{question_id}/like",
    response_model=LikeStateResponse,
    summary="点赞问题（幂等）",
    responses=ERROR_RESPONSES,
)
def like_question(
    user: CurrentUserDep,
    session: SessionDep,
    question_id: Annotated[int, Path(ge=1)],
) -> LikeStateResponse:
    return question_service.like(session, user, question_id)


@router.delete(
    "/{question_id}/like",
    response_model=LikeStateResponse,
    summary="取消点赞问题（幂等）",
    responses=ERROR_RESPONSES,
)
def unlike_question(
    user: CurrentUserDep,
    session: SessionDep,
    question_id: Annotated[int, Path(ge=1)],
) -> LikeStateResponse:
    return question_service.unlike(session, user, question_id)


@router.put(
    "/{question_id}/favorite",
    response_model=FavoriteStateResponse,
    summary="收藏问题（幂等）",
    responses=ERROR_RESPONSES,
)
def favorite_question(
    user: CurrentUserDep,
    session: SessionDep,
    question_id: Annotated[int, Path(ge=1)],
) -> FavoriteStateResponse:
    return question_service.favorite(session, user, question_id)


@router.delete(
    "/{question_id}/favorite",
    response_model=FavoriteStateResponse,
    summary="取消收藏问题（幂等）",
    responses=ERROR_RESPONSES,
)
def unfavorite_question(
    user: CurrentUserDep,
    session: SessionDep,
    question_id: Annotated[int, Path(ge=1)],
) -> FavoriteStateResponse:
    return question_service.unfavorite(session, user, question_id)


@router.post(
    "/{question_id}/solve",
    response_model=QuestionDetail,
    summary="标记问题已解决",
    description="仅提问者本人或管理员可操作。",
    responses=ERROR_RESPONSES,
)
def solve_question(
    user: CurrentUserDep,
    session: SessionDep,
    question_id: Annotated[int, Path(ge=1)],
) -> QuestionDetail:
    return question_service.set_solved(session, user, question_id, True)


@router.delete(
    "/{question_id}/solve",
    response_model=QuestionDetail,
    summary="取消已解决状态",
    responses=ERROR_RESPONSES,
)
def unsolve_question(
    user: CurrentUserDep,
    session: SessionDep,
    question_id: Annotated[int, Path(ge=1)],
) -> QuestionDetail:
    return question_service.set_solved(session, user, question_id, False)


@router.post(
    "/{question_id}/accept",
    response_model=QuestionDetail,
    summary="采纳回答",
    description="仅提问者本人或管理员可操作；采纳后问题自动标记为已解决。",
    responses=ERROR_RESPONSES,
)
def accept_answer(
    payload: AcceptAnswerRequest,
    user: CurrentUserDep,
    session: SessionDep,
    question_id: Annotated[int, Path(ge=1)],
) -> QuestionDetail:
    return question_service.accept_answer(session, user, question_id, payload.answer_id)


@router.delete(
    "/{question_id}/accept",
    response_model=QuestionDetail,
    summary="取消采纳",
    responses=ERROR_RESPONSES,
)
def cancel_accept(
    user: CurrentUserDep,
    session: SessionDep,
    question_id: Annotated[int, Path(ge=1)],
) -> QuestionDetail:
    return question_service.cancel_accept(session, user, question_id)


@router.get(
    "/{question_id}/answers",
    response_model=AnswerListResponse,
    summary="问题下的回答列表",
    description="sort 可选 oldest（默认）/ newest / hottest。",
    responses=ERROR_RESPONSES,
)
def list_answers(
    session: SessionDep,
    params: Annotated[PageParams, Depends()],
    question_id: Annotated[int, Path(ge=1)],
    sort: str = Query("oldest", description="oldest / newest / hottest"),
) -> AnswerListResponse:
    return answer_service.list_for_question(
        session, question_id, sort=sort, page=params.page, page_size=params.page_size
    )


@router.post(
    "/{question_id}/answers",
    response_model=AnswerDetail,
    status_code=status.HTTP_201_CREATED,
    summary="发布回答",
    description="需要登录；发布后问题的回答数会自动 +1。",
    responses=ERROR_RESPONSES,
)
def create_answer(
    payload: AnswerCreateRequest,
    user: CurrentUserDep,
    session: SessionDep,
    question_id: Annotated[int, Path(ge=1)],
) -> AnswerDetail:
    return answer_service.create(session, user, question_id, payload)
