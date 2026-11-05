"""收藏业务逻辑（问题与回答统一入口）。"""

from __future__ import annotations

from typing import Optional

from app.core.context import CurrentUser
from app.core.errors import not_found, validation_failed
from app.core.pagination import Page
from app.db.database import Session
from app.repositories import answers as answers_repo
from app.repositories import favorites as favorites_repo
from app.repositories import questions as questions_repo
from app.schemas.common import FavoriteStateResponse
from app.schemas.favorite import FavoriteItem

VALID_TARGET_TYPES = ("question", "answer")


def _check_target_type(target_type: str) -> str:
    if target_type not in VALID_TARGET_TYPES:
        raise validation_failed(
            f"不支持的收藏类型：{target_type}",
            details=[{"field": "target_type", "message": "可选值：question, answer"}],
        )
    return target_type


def _ensure_target_exists(session: Session, target_type: str, target_id: int) -> None:
    if target_type == "question":
        if questions_repo.get_by_id(session, target_id) is None:
            raise not_found("问题不存在或已被删除")
    else:
        if answers_repo.get_by_id(session, target_id) is None:
            raise not_found("回答不存在或已被删除")


def _current_count(session: Session, target_type: str, target_id: int) -> int:
    if target_type == "question":
        return questions_repo.adjust_favorites_count(session, target_id, 0)
    return answers_repo.adjust_favorites_count(session, target_id, 0)


def favorite(
    session: Session, viewer: CurrentUser, target_type: str, target_id: int
) -> FavoriteStateResponse:
    """收藏（幂等）。"""
    _check_target_type(target_type)
    _ensure_target_exists(session, target_type, target_id)

    if favorites_repo.add(session, viewer.id, target_type, target_id):
        if target_type == "question":
            questions_repo.adjust_favorites_count(session, target_id, 1)
        else:
            answers_repo.adjust_favorites_count(session, target_id, 1)

    return FavoriteStateResponse(favorited=True, favorites_count=_current_count(session, target_type, target_id))


def unfavorite(
    session: Session, viewer: CurrentUser, target_type: str, target_id: int
) -> FavoriteStateResponse:
    """取消收藏（幂等）。"""
    _check_target_type(target_type)
    _ensure_target_exists(session, target_type, target_id)

    if favorites_repo.remove(session, viewer.id, target_type, target_id):
        if target_type == "question":
            questions_repo.adjust_favorites_count(session, target_id, -1)
        else:
            answers_repo.adjust_favorites_count(session, target_id, -1)

    return FavoriteStateResponse(favorited=False, favorites_count=_current_count(session, target_type, target_id))


def list_mine(
    session: Session,
    viewer: CurrentUser,
    *,
    target_type: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> Page[FavoriteItem]:
    """我的收藏列表，可按类型过滤。"""
    if target_type is not None:
        _check_target_type(target_type)

    rows, total = favorites_repo.list_for_user(
        session, viewer.id, target_type=target_type, limit=page_size, offset=(page - 1) * page_size
    )
    return Page.build([FavoriteItem.from_row(row) for row in rows], total, page, page_size)
