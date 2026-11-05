"""回答表与回答点赞的读写。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from app.core.errors import validation_failed
from app.core.utils import make_like_pattern, utc_now_iso
from app.db.database import Session

ANSWER_SELECT = """
SELECT
    a.id AS id,
    a.question_id AS question_id,
    a.author_id AS author_id,
    a.content AS content,
    a.likes_count AS likes_count,
    a.favorites_count AS favorites_count,
    a.is_accepted AS is_accepted,
    a.created_at AS created_at,
    a.updated_at AS updated_at,
    u.username AS author_username,
    u.nickname AS author_nickname,
    u.avatar_url AS author_avatar_url
FROM answers a
JOIN users u ON u.id = a.author_id
"""

SORT_EXPRESSIONS: Dict[str, str] = {
    "oldest": "a.created_at ASC, a.id ASC",
    "newest": "a.created_at DESC, a.id DESC",
    "hottest": "a.is_accepted DESC, a.likes_count DESC, a.created_at ASC",
}
DEFAULT_SORT = "oldest"


def sort_expression(sort: Optional[str]) -> str:
    key = (sort or DEFAULT_SORT).strip().lower()
    if key not in SORT_EXPRESSIONS:
        raise validation_failed(
            f"不支持的排序方式：{sort}",
            details=[{"field": "sort", "message": f"可选值：{', '.join(SORT_EXPRESSIONS)}"}],
        )
    return SORT_EXPRESSIONS[key]


def create(session: Session, *, question_id: int, author_id: int, content: str) -> int:
    """创建回答，并同步问题的回答数。"""
    now = utc_now_iso()
    answer_id = session.insert(
        """
        INSERT INTO answers (question_id, author_id, content, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (question_id, author_id, content, now, now),
    )
    session.execute(
        "UPDATE questions SET answers_count = answers_count + 1, updated_at = ? WHERE id = ?",
        (now, question_id),
    )
    return answer_id


def get_by_id(session: Session, answer_id: int) -> Optional[Dict[str, Any]]:
    return session.query_one(f"{ANSWER_SELECT} WHERE a.id = ?", (answer_id,))


def list_for_question(
    session: Session,
    question_id: int,
    *,
    sort: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    total = int(
        session.query_value("SELECT COUNT(*) FROM answers WHERE question_id = ?", (question_id,), default=0) or 0
    )
    rows = session.query_all(
        f"{ANSWER_SELECT} WHERE a.question_id = ? ORDER BY {sort_expression(sort)} LIMIT ? OFFSET ?",
        (question_id, limit, offset),
    )
    return rows, total


def list_by_author(
    session: Session, author_id: int, *, limit: int = 20, offset: int = 0
) -> Tuple[List[Dict[str, Any]], int]:
    total = int(
        session.query_value("SELECT COUNT(*) FROM answers WHERE author_id = ?", (author_id,), default=0) or 0
    )
    rows = session.query_all(
        f"{ANSWER_SELECT} WHERE a.author_id = ? ORDER BY a.created_at DESC, a.id DESC LIMIT ? OFFSET ?",
        (author_id, limit, offset),
    )
    return rows, total


def update(session: Session, answer_id: int, content: str) -> None:
    session.execute(
        "UPDATE answers SET content = ?, updated_at = ? WHERE id = ?",
        (content, utc_now_iso(), answer_id),
    )


def delete(session: Session, answer_id: int) -> Optional[Dict[str, Any]]:
    """删除回答，并修正所属问题的回答数与采纳状态。

    返回被删除的回答行；不存在时返回 None。
    """
    row = get_by_id(session, answer_id)
    if row is None:
        return None
    question_id = int(row["question_id"])
    session.execute("DELETE FROM answers WHERE id = ?", (answer_id,))
    session.execute(
        "UPDATE questions SET answers_count = MAX(answers_count - 1, 0), updated_at = ? WHERE id = ?",
        (utc_now_iso(), question_id),
    )
    if row.get("is_accepted"):
        # 采纳的回答被删除后清空采纳标记，但保留“已解决”状态（由提问者决定）
        session.execute(
            "UPDATE questions SET accepted_answer_id = NULL WHERE id = ? AND accepted_answer_id = ?",
            (question_id, answer_id),
        )
    return row


def like(session: Session, answer_id: int, user_id: int) -> Dict[str, Any]:
    cursor = session.execute(
        "INSERT OR IGNORE INTO answer_likes (answer_id, user_id, created_at) VALUES (?, ?, ?)",
        (answer_id, user_id, utc_now_iso()),
    )
    if cursor.rowcount:
        session.execute("UPDATE answers SET likes_count = likes_count + 1 WHERE id = ?", (answer_id,))
    count = int(session.query_value("SELECT likes_count FROM answers WHERE id = ?", (answer_id,), default=0) or 0)
    return {"liked": True, "likes_count": count}


def unlike(session: Session, answer_id: int, user_id: int) -> Dict[str, Any]:
    cursor = session.execute(
        "DELETE FROM answer_likes WHERE answer_id = ? AND user_id = ?", (answer_id, user_id)
    )
    if cursor.rowcount:
        session.execute("UPDATE answers SET likes_count = MAX(likes_count - 1, 0) WHERE id = ?", (answer_id,))
    count = int(session.query_value("SELECT likes_count FROM answers WHERE id = ?", (answer_id,), default=0) or 0)
    return {"liked": False, "likes_count": count}


def is_liked(session: Session, answer_id: int, user_id: int) -> bool:
    return session.exists("SELECT 1 FROM answer_likes WHERE answer_id = ? AND user_id = ?", (answer_id, user_id))


# ---------------------------------------------------------------- 采纳
def accept(session: Session, question_id: int, answer_id: int) -> None:
    """采纳回答：同一问题最多只有一个采纳回答，并标记问题为已解决。"""
    now = utc_now_iso()
    session.execute(
        "UPDATE answers SET is_accepted = CASE WHEN id = ? THEN 1 ELSE 0 END WHERE question_id = ?",
        (answer_id, question_id),
    )
    session.execute(
        "UPDATE answers SET updated_at = ? WHERE id = ?", (now, answer_id)
    )
    session.execute(
        "UPDATE questions SET accepted_answer_id = ?, is_solved = 1, updated_at = ? WHERE id = ?",
        (answer_id, now, question_id),
    )


def clear_accept(session: Session, question_id: int) -> None:
    """取消采纳，问题回到未解决状态。"""
    now = utc_now_iso()
    session.execute("UPDATE answers SET is_accepted = 0 WHERE question_id = ?", (question_id,))
    session.execute(
        "UPDATE questions SET accepted_answer_id = NULL, is_solved = 0, updated_at = ? WHERE id = ?",
        (now, question_id),
    )

def adjust_favorites_count(session: Session, answer_id: int, delta: int) -> int:
    """调整回答的收藏数（不会小于 0），返回最新值。"""
    if delta:
        session.execute(
            "UPDATE answers SET favorites_count = MAX(favorites_count + ?, 0) WHERE id = ?",
            (delta, answer_id),
        )
    return int(
        session.query_value("SELECT favorites_count FROM answers WHERE id = ?", (answer_id,), default=0) or 0
    )


def search(
    session: Session, keyword: str, *, limit: int = 20, offset: int = 0
) -> Tuple[List[Dict[str, Any]], int]:
    """按回答内容做关键词搜索。"""
    pattern = make_like_pattern(keyword)
    total = int(
        session.query_value(
            "SELECT COUNT(*) FROM answers a WHERE a.content LIKE ? ESCAPE '\\'", (pattern,), default=0
        )
        or 0
    )
    rows = session.query_all(
        f"{ANSWER_SELECT} WHERE a.content LIKE ? ESCAPE '\\' "
        "ORDER BY a.created_at DESC, a.id DESC LIMIT ? OFFSET ?",
        (pattern, limit, offset),
    )
    return rows, total
