"""问题相关业务逻辑。"""

from __future__ import annotations

import hashlib
import time

from typing import Any, Dict, List, Optional, Sequence

from app.core.context import CurrentUser
from app.core.errors import bad_request, forbidden, not_found
from app.core.pagination import Page
from app.db.database import Session
from app.repositories import answers as answers_repo
from app.repositories import categories as categories_repo
from app.repositories import favorites as favorites_repo
from app.repositories import questions as questions_repo
from app.schemas.common import FavoriteStateResponse, LikeStateResponse
from app.schemas.question import (
    QuestionBrief,
    QuestionCreateRequest,
    QuestionDetail,
    QuestionUpdateRequest,
)
from app.services.permissions import ensure_can_mark_resolved, ensure_owner_or_admin


def get_row_or_404(session: Session, question_id: int) -> Dict[str, Any]:
    row = questions_repo.get_by_id(session, question_id)
    if row is None:
        raise not_found("问题不存在或已被删除")
    return row


def to_detail(
    session: Session,
    row: Dict[str, Any],
    viewer: Optional[CurrentUser],
) -> QuestionDetail:
    question_id = int(row["id"])
    is_liked = None
    is_favorited = None
    if viewer is not None:
        is_liked = questions_repo.is_liked(session, question_id, viewer.id)
        is_favorited = favorites_repo.exists(session, viewer.id, "question", question_id)
    return QuestionDetail.from_row(
        row, questions_repo.tags_for(session, question_id), is_liked=is_liked, is_favorited=is_favorited
    )


def to_brief_list(session: Session, rows: Sequence[Dict[str, Any]]) -> List[QuestionBrief]:
    tags_map = questions_repo.tags_for_many(session, [int(row["id"]) for row in rows])
    return [QuestionBrief.from_row(row, tags_map.get(int(row["id"]), [])) for row in rows]


def create(session: Session, viewer: CurrentUser, payload: QuestionCreateRequest) -> QuestionDetail:
    category = categories_repo.resolve(
        session, category_id=payload.category_id, category_slug=payload.category_slug
    )
    question_id = questions_repo.create(
        session,
        author_id=viewer.id,
        title=payload.title,
        content=payload.content,
        category_id=int(category["id"]) if category else None,
        tags=payload.tags,
    )
    return to_detail(session, get_row_or_404(session, question_id), viewer)


def list_questions(
    session: Session,
    *,
    keyword: Optional[str] = None,
    category: Optional[str] = None,
    category_id: Optional[int] = None,
    tag: Optional[str] = None,
    author_id: Optional[int] = None,
    is_solved: Optional[bool] = None,
    only_unanswered: bool = False,
    sort: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> Page[QuestionBrief]:
    """分类 / 关键词 / 标签筛选 + 排序 + 分页的问题列表。"""
    resolved_category_id = category_id
    if category:
        category_row = categories_repo.resolve(session, category_slug=category)
        resolved_category_id = int(category_row["id"]) if category_row else None

    rows, total = questions_repo.list_questions(
        session,
        keyword=keyword,
        category_id=resolved_category_id,
        tag=tag,
        author_id=author_id,
        is_solved=is_solved,
        only_unanswered=only_unanswered,
        sort=sort,
        limit=page_size,
        offset=(page - 1) * page_size,
    )
    return Page.build(to_brief_list(session, rows), total, page, page_size)

def get_detail(
    session: Session,
    question_id: int,
    viewer: Optional[CurrentUser],
    *,
    count_view: bool = True,
    device_id: Optional[str] = None,
) -> QuestionDetail:
    row = get_row_or_404(session, question_id)

    if count_view:
        if device_id:
            device_hash = hashlib.sha256(device_id.encode("utf-8")).hexdigest()
            questions_repo.increment_views_once_per_device(
                session, question_id, device_hash, now_ts=int(time.time())
            )
        else:
            questions_repo.increment_views(session, question_id)

        row["views_count"] = int(
            session.query_value(
                "SELECT views_count FROM questions WHERE id = ?",
                (question_id,),
                default=0,
            )
        )

    return to_detail(session, row, viewer)

def update(
    session: Session, viewer: CurrentUser, question_id: int, payload: QuestionUpdateRequest
) -> QuestionDetail:
    row = get_row_or_404(session, question_id)
    ensure_owner_or_admin(viewer, int(row["author_id"]), target="问题")

    changes: Dict[str, Any] = {}
    for field in ("title", "content"):
        value = getattr(payload, field)
        if value is not None:
            changes[field] = value

    if payload.category_id is not None or payload.category_slug:
        category = categories_repo.resolve(
            session, category_id=payload.category_id, category_slug=payload.category_slug
        )
        changes["category_id"] = int(category["id"]) if category else None

    questions_repo.update(session, question_id, changes)

    if payload.tags is not None:
        questions_repo.set_tags(session, question_id, payload.tags)

    return to_detail(session, get_row_or_404(session, question_id), viewer)


def delete(session: Session, viewer: CurrentUser, question_id: int) -> None:
    row = get_row_or_404(session, question_id)
    ensure_owner_or_admin(viewer, int(row["author_id"]), target="问题")
    # 问题下的回答、点赞、收藏由外键级联删除
    questions_repo.delete(session, question_id)


def set_solved(
    session: Session, viewer: CurrentUser, question_id: int, solved: bool
) -> QuestionDetail:
    row = get_row_or_404(session, question_id)
    ensure_can_mark_resolved(viewer, int(row["author_id"]))
    questions_repo.set_solved(session, question_id, solved)
    return to_detail(session, get_row_or_404(session, question_id), viewer)


def accept_answer(
    session: Session, viewer: CurrentUser, question_id: int, answer_id: int
) -> QuestionDetail:
    """采纳回答（仅提问者或管理员）。"""
    row = get_row_or_404(session, question_id)
    ensure_can_mark_resolved(viewer, int(row["author_id"]))

    answer = answers_repo.get_by_id(session, answer_id)
    if answer is None:
        raise not_found("要采纳的回答不存在")
    if int(answer["question_id"]) != question_id:
        raise bad_request("该回答不属于当前问题", code="answer_question_mismatch")

    answers_repo.accept(session, question_id, answer_id)
    return to_detail(session, get_row_or_404(session, question_id), viewer)


def cancel_accept(session: Session, viewer: CurrentUser, question_id: int) -> QuestionDetail:
    row = get_row_or_404(session, question_id)
    ensure_can_mark_resolved(viewer, int(row["author_id"]))
    if row.get("accepted_answer_id") is None:
        raise bad_request("当前问题还没有采纳任何回答", code="no_accepted_answer")
    answers_repo.clear_accept(session, question_id)
    return to_detail(session, get_row_or_404(session, question_id), viewer)


def like(session: Session, viewer: CurrentUser, question_id: int) -> LikeStateResponse:
    get_row_or_404(session, question_id)
    return LikeStateResponse(**questions_repo.like(session, question_id, viewer.id))


def unlike(session: Session, viewer: CurrentUser, question_id: int) -> LikeStateResponse:
    get_row_or_404(session, question_id)
    return LikeStateResponse(**questions_repo.unlike(session, question_id, viewer.id))


def favorite(session: Session, viewer: CurrentUser, question_id: int) -> FavoriteStateResponse:
    row = get_row_or_404(session, question_id)
    if favorites_repo.add(session, viewer.id, "question", question_id):
        questions_repo.adjust_favorites_count(session, question_id, 1)
    count = questions_repo.adjust_favorites_count(session, question_id, 0)
    return FavoriteStateResponse(favorited=True, favorites_count=count)


def unfavorite(session: Session, viewer: CurrentUser, question_id: int) -> FavoriteStateResponse:
    get_row_or_404(session, question_id)
    if favorites_repo.remove(session, viewer.id, "question", question_id):
        questions_repo.adjust_favorites_count(session, question_id, -1)
    count = questions_repo.adjust_favorites_count(session, question_id, 0)
    return FavoriteStateResponse(favorited=False, favorites_count=count)
