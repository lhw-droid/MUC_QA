"""回答相关业务逻辑。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from app.core.context import CurrentUser
from app.core.errors import not_found
from app.core.pagination import Page
from app.db.database import Session
from app.repositories import answers as answers_repo
from app.repositories import favorites as favorites_repo
from app.repositories import questions as questions_repo
from app.schemas.answer import (
    AnswerBrief,
    AnswerCreateRequest,
    AnswerDetail,
    AnswerListResponse,
    AnswerUpdateRequest,
)
from app.schemas.common import FavoriteStateResponse, LikeStateResponse
from app.services.permissions import ensure_owner_or_admin


def get_row_or_404(session: Session, answer_id: int) -> Dict[str, Any]:
    row = answers_repo.get_by_id(session, answer_id)
    if row is None:
        raise not_found("回答不存在或已被删除")
    return row


def _question_title(session: Session, question_id: int) -> str:
    row = questions_repo.get_by_id(session, question_id)
    return row["title"] if row else ""


def to_detail(session: Session, row: Dict[str, Any], viewer: Optional[CurrentUser]) -> AnswerDetail:
    is_liked = None
    if viewer is not None:
        is_liked = answers_repo.is_liked(session, int(row["id"]), viewer.id)
    return AnswerDetail.from_row(row, is_liked=is_liked)


def to_brief(row: Dict[str, Any]) -> AnswerBrief:
    return AnswerBrief.from_row(row)


def create(
    session: Session, viewer: CurrentUser, question_id: int, payload: AnswerCreateRequest
) -> AnswerDetail:
    question = questions_repo.get_by_id(session, question_id)
    if question is None:
        raise not_found("问题不存在或已被删除")

    answer_id = answers_repo.create(
        session, question_id=question_id, author_id=viewer.id, content=payload.content
    )
    return to_detail(session, get_row_or_404(session, answer_id), viewer)


def get_detail(session: Session, answer_id: int, viewer: Optional[CurrentUser]) -> AnswerDetail:
    return to_detail(session, get_row_or_404(session, answer_id), viewer)


def list_for_question(
    session: Session,
    question_id: int,
    *,
    sort: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> AnswerListResponse:
    question = questions_repo.get_by_id(session, question_id)
    if question is None:
        raise not_found("问题不存在或已被删除")

    rows, total = answers_repo.list_for_question(
        session, question_id, sort=sort, limit=page_size, offset=(page - 1) * page_size
    )
    return AnswerListResponse.build(
        question_id=question_id,
        question_title=question["title"],
        items=[to_brief(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        accepted_answer_id=question.get("accepted_answer_id"),
    )


def update(
    session: Session, viewer: CurrentUser, answer_id: int, payload: AnswerUpdateRequest
) -> AnswerDetail:
    row = get_row_or_404(session, answer_id)
    ensure_owner_or_admin(viewer, int(row["author_id"]), target="回答")
    answers_repo.update(session, answer_id, payload.content)
    return to_detail(session, get_row_or_404(session, answer_id), viewer)


def delete(session: Session, viewer: CurrentUser, answer_id: int) -> None:
    row = get_row_or_404(session, answer_id)
    ensure_owner_or_admin(viewer, int(row["author_id"]), target="回答")
    answers_repo.delete(session, answer_id)


def list_by_author(
    session: Session, author_id: int, *, page: int = 1, page_size: int = 20
) -> Page[AnswerBrief]:
    rows, total = answers_repo.list_by_author(
        session, author_id, limit=page_size, offset=(page - 1) * page_size
    )
    return Page.build([to_brief(row) for row in rows], total, page, page_size)


def like(session: Session, viewer: CurrentUser, answer_id: int) -> LikeStateResponse:
    get_row_or_404(session, answer_id)
    return LikeStateResponse(**answers_repo.like(session, answer_id, viewer.id))


def unlike(session: Session, viewer: CurrentUser, answer_id: int) -> LikeStateResponse:
    get_row_or_404(session, answer_id)
    return LikeStateResponse(**answers_repo.unlike(session, answer_id, viewer.id))


def favorite(session: Session, viewer: CurrentUser, answer_id: int) -> FavoriteStateResponse:
    get_row_or_404(session, answer_id)
    if favorites_repo.add(session, viewer.id, "answer", answer_id):
        answers_repo.adjust_favorites_count(session, answer_id, 1)
    count = answers_repo.adjust_favorites_count(session, answer_id, 0)
    return FavoriteStateResponse(favorited=True, favorites_count=count)


def unfavorite(session: Session, viewer: CurrentUser, answer_id: int) -> FavoriteStateResponse:
    get_row_or_404(session, answer_id)
    if favorites_repo.remove(session, viewer.id, "answer", answer_id):
        answers_repo.adjust_favorites_count(session, answer_id, -1)
    count = answers_repo.adjust_favorites_count(session, answer_id, 0)
    return FavoriteStateResponse(favorited=False, favorites_count=count)
