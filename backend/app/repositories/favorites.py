"""收藏表读写（问题与回答共用）。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from app.core.errors import validation_failed
from app.core.utils import utc_now_iso
from app.db.database import Session

TARGET_TYPES = ("question", "answer")


def _check_target_type(target_type: str) -> str:
    if target_type not in TARGET_TYPES:
        raise validation_failed(
            f"不支持的收藏类型：{target_type}",
            details=[{"field": "target_type", "message": "可选值：question, answer"}],
        )
    return target_type


QUESTION_FAVORITE_SELECT = """
SELECT
    f.id AS favorite_id,
    f.target_type AS target_type,
    f.created_at AS favorited_at,
    q.id AS target_id,
    q.id AS question_id,
    q.title AS title,
    q.content AS content,
    u.username AS author_username,
    u.nickname AS author_nickname
FROM favorites f
JOIN questions q ON q.id = f.target_id
JOIN users u ON u.id = q.author_id
WHERE f.user_id = ? AND f.target_type = 'question'
"""

ANSWER_FAVORITE_SELECT = """
SELECT
    f.id AS favorite_id,
    f.target_type AS target_type,
    f.created_at AS favorited_at,
    a.id AS target_id,
    a.question_id AS question_id,
    q.title AS title,
    a.content AS content,
    u.username AS author_username,
    u.nickname AS author_nickname
FROM favorites f
JOIN answers a ON a.id = f.target_id
JOIN questions q ON q.id = a.question_id
JOIN users u ON u.id = a.author_id
WHERE f.user_id = ? AND f.target_type = 'answer'
"""


def add(session: Session, user_id: int, target_type: str, target_id: int) -> bool:
    """添加收藏，返回是否新增加（重复收藏返回 False）。"""
    _check_target_type(target_type)
    cursor = session.execute(
        """
        INSERT OR IGNORE INTO favorites (user_id, target_type, target_id, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (user_id, target_type, target_id, utc_now_iso()),
    )
    return bool(cursor.rowcount)


def remove(session: Session, user_id: int, target_type: str, target_id: int) -> bool:
    """取消收藏，返回是否真的删除了记录。"""
    _check_target_type(target_type)
    cursor = session.execute(
        "DELETE FROM favorites WHERE user_id = ? AND target_type = ? AND target_id = ?",
        (user_id, target_type, target_id),
    )
    return bool(cursor.rowcount)


def exists(session: Session, user_id: int, target_type: str, target_id: int) -> bool:
    return session.exists(
        "SELECT 1 FROM favorites WHERE user_id = ? AND target_type = ? AND target_id = ?",
        (user_id, target_type, target_id),
    )


def count_for_user(session: Session, user_id: int, target_type: Optional[str] = None) -> int:
    if target_type:
        _check_target_type(target_type)
        return int(
            session.query_value(
                "SELECT COUNT(*) FROM favorites WHERE user_id = ? AND target_type = ?",
                (user_id, target_type),
                default=0,
            )
            or 0
        )
    return int(
        session.query_value("SELECT COUNT(*) FROM favorites WHERE user_id = ?", (user_id,), default=0) or 0
    )


def list_for_user(
    session: Session,
    user_id: int,
    *,
    target_type: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    """列出某用户的收藏，按收藏时间倒序，返回 (数据行, 总数)。"""
    if target_type:
        _check_target_type(target_type)

    if target_type == "question":
        sql = f"{QUESTION_FAVORITE_SELECT} ORDER BY f.created_at DESC, f.id DESC LIMIT ? OFFSET ?"
    elif target_type == "answer":
        sql = f"{ANSWER_FAVORITE_SELECT} ORDER BY f.created_at DESC, f.id DESC LIMIT ? OFFSET ?"
    else:
        sql = (
            f"SELECT * FROM ({QUESTION_FAVORITE_SELECT} UNION ALL {ANSWER_FAVORITE_SELECT}) "
            "ORDER BY favorited_at DESC, favorite_id DESC LIMIT ? OFFSET ?"
        )
        params = [user_id, user_id, limit, offset]
        return session.query_all(sql, params), count_for_user(session, user_id)

    rows = session.query_all(sql, (user_id, limit, offset))
    return rows, count_for_user(session, user_id, target_type)
