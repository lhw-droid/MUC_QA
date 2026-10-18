"""分类表读写。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.core.errors import not_found
from app.db.database import Session

CATEGORY_COLUMNS = """
    c.id AS id, c.slug AS slug, c.name AS name, c.description AS description,
    c.sort_order AS sort_order,
    (SELECT COUNT(*) FROM questions q WHERE q.category_id = c.id) AS questions_count
"""


def list_all(session: Session) -> List[Dict[str, Any]]:
    return session.query_all(
        f"SELECT {CATEGORY_COLUMNS} FROM categories c ORDER BY c.sort_order ASC, c.id ASC"
    )


def get_by_id(session: Session, category_id: int) -> Optional[Dict[str, Any]]:
    return session.query_one(f"SELECT {CATEGORY_COLUMNS} FROM categories c WHERE c.id = ?", (category_id,))


def get_by_slug(session: Session, slug: str) -> Optional[Dict[str, Any]]:
    return session.query_one(
        f"SELECT {CATEGORY_COLUMNS} FROM categories c WHERE c.slug = ? COLLATE NOCASE", (slug,)
    )


def resolve(
    session: Session,
    *,
    category_id: Optional[int] = None,
    category_slug: Optional[str] = None,
    required: bool = False,
) -> Optional[Dict[str, Any]]:
    """按 ID 或 slug 定位分类；未提供时返回 None，提供了但不存在则报 404。"""
    if category_id is None and not category_slug:
        if required:
            raise not_found("请选择问题分类")
        return None
    row = None
    if category_id is not None:
        row = get_by_id(session, category_id)
    if row is None and category_slug:
        row = get_by_slug(session, category_slug)
    if row is None:
        raise not_found("指定的分类不存在")
    return row
