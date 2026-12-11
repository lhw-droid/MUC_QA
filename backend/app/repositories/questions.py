"""问题表、标签、点赞的读写。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from app.core.errors import validation_failed
from app.core.utils import make_like_pattern, utc_now_iso
from app.db.database import Session

QUESTION_SELECT = """
SELECT
    q.id AS id,
    q.author_id AS author_id,
    q.category_id AS category_id,
    q.title AS title,
    q.content AS content,
    q.views_count AS views_count,
    q.answers_count AS answers_count,
    q.likes_count AS likes_count,
    q.favorites_count AS favorites_count,
    q.is_solved AS is_solved,
    q.accepted_answer_id AS accepted_answer_id,
    q.created_at AS created_at,
    q.updated_at AS updated_at,
    u.username AS author_username,
    u.nickname AS author_nickname,
    u.avatar_url AS author_avatar_url,
    c.slug AS category_slug,
    c.name AS category_name,
    c.description AS category_description,
    c.sort_order AS category_sort_order
FROM questions q
JOIN users u ON u.id = q.author_id
LEFT JOIN categories c ON c.id = q.category_id
"""

# 排序白名单：键值对中的值会被直接拼进 SQL，因此只能来自这里
SORT_EXPRESSIONS: Dict[str, str] = {
    "newest": "q.created_at DESC, q.id DESC",
    "oldest": "q.created_at ASC, q.id ASC",
    "updated": "q.updated_at DESC, q.id DESC",
    "hottest": "(q.likes_count * 5 + q.answers_count * 3 + q.favorites_count * 2) DESC, q.views_count DESC, q.id DESC",
    "most_answers": "q.answers_count DESC, q.created_at DESC",
    "most_views": "q.views_count DESC, q.created_at DESC",
    "most_likes": "q.likes_count DESC, q.created_at DESC",
}
DEFAULT_SORT = "newest"

UPDATABLE_FIELDS = ("title", "content", "category_id")


def sort_expression(sort: Optional[str]) -> str:
    key = (sort or DEFAULT_SORT).strip().lower()
    if key not in SORT_EXPRESSIONS:
        raise validation_failed(
            f"不支持的排序方式：{sort}",
            details=[{"field": "sort", "message": f"可选值：{', '.join(SORT_EXPRESSIONS)}"}],
        )
    return SORT_EXPRESSIONS[key]


def create(
    session: Session,
    *,
    author_id: int,
    title: str,
    content: str,
    category_id: Optional[int] = None,
    tags: Optional[Sequence[str]] = None,
) -> int:
    now = utc_now_iso()
    question_id = session.insert(
        """
        INSERT INTO questions (author_id, category_id, title, content, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (author_id, category_id, title, content, now, now),
    )
    if tags:
        set_tags(session, question_id, tags)
    return question_id


def get_by_id(session: Session, question_id: int) -> Optional[Dict[str, Any]]:
    return session.query_one(f"{QUESTION_SELECT} WHERE q.id = ?", (question_id,))


def list_questions(
    session: Session,
    *,
    keyword: Optional[str] = None,
    category_id: Optional[int] = None,
    tag: Optional[str] = None,
    author_id: Optional[int] = None,
    is_solved: Optional[bool] = None,
    only_unanswered: bool = False,
    sort: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    """按条件分页查询问题，返回 (数据行, 总数)。"""
    conditions: List[str] = []
    params: List[Any] = []

    if keyword:
        pattern = make_like_pattern(keyword)
        conditions.append("(q.title LIKE ? ESCAPE '\\' OR q.content LIKE ? ESCAPE '\\')")
        params.extend([pattern, pattern])
    if category_id is not None:
        conditions.append("q.category_id = ?")
        params.append(category_id)
    if author_id is not None:
        conditions.append("q.author_id = ?")
        params.append(author_id)
    if tag:
        conditions.append(
            "q.id IN (SELECT qt.question_id FROM question_tags qt "
            "JOIN tags t ON t.id = qt.tag_id WHERE t.name = ? COLLATE NOCASE)"
        )
        params.append(tag)
    if is_solved is not None:
        conditions.append("q.is_solved = ?")
        params.append(1 if is_solved else 0)
    if only_unanswered:
        conditions.append("q.answers_count = 0")

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    total = int(
        session.query_value(f"SELECT COUNT(*) FROM questions q {where_sql}", params, default=0) or 0
    )
    rows = session.query_all(
        f"{QUESTION_SELECT} {where_sql} ORDER BY {sort_expression(sort)} LIMIT ? OFFSET ?",
        [*params, limit, offset],
    )
    return rows, total


def update(session: Session, question_id: int, changes: Mapping[str, Any]) -> None:
    updates = {key: value for key, value in changes.items() if key in UPDATABLE_FIELDS}
    if not updates:
        return
    assignments = ", ".join(f"{key} = ?" for key in updates)
    params: List[Any] = list(updates.values())
    params.extend([utc_now_iso(), question_id])
    session.execute(f"UPDATE questions SET {assignments}, updated_at = ? WHERE id = ?", params)


def delete(session: Session, question_id: int) -> None:
    session.execute("DELETE FROM questions WHERE id = ?", (question_id,))


def increment_views(session: Session, question_id: int, *, amount: int = 1) -> None:
    session.execute("UPDATE questions SET views_count = views_count + ? WHERE id = ?", (amount, question_id))


def increment_views_once_per_device(
    session: Session,
    question_id: int,
    device_hash: str,
    *,
    now_ts: int,
    window_seconds: int = 8 * 60 * 60,
) -> bool:
    """同一问题和浏览器在时间窗内只计一次；返回本次是否计数。"""
    cursor = session.execute(
        """
        INSERT INTO question_view_visits (question_id, device_hash, last_counted_at)
        VALUES (?, ?, ?)
        ON CONFLICT (question_id, device_hash)
        DO UPDATE SET last_counted_at = excluded.last_counted_at
        WHERE question_view_visits.last_counted_at <= ?
        """,
        (question_id, device_hash, now_ts, now_ts - window_seconds),
    )
    if cursor.rowcount == 0:
        return False

    increment_views(session, question_id)
    return True

def set_solved(session: Session, question_id: int, solved: bool) -> None:
    session.execute(
        "UPDATE questions SET is_solved = ?, updated_at = ? WHERE id = ?",
        (1 if solved else 0, utc_now_iso(), question_id),
    )


def set_accepted_answer(session: Session, question_id: int, answer_id: Optional[int]) -> None:
    session.execute(
        "UPDATE questions SET accepted_answer_id = ?, updated_at = ? WHERE id = ?",
        (answer_id, utc_now_iso(), question_id),
    )


def adjust_favorites_count(session: Session, question_id: int, delta: int) -> int:
    """调整收藏数（不会小于 0），返回最新值。"""
    if delta:
        session.execute(
            "UPDATE questions SET favorites_count = MAX(favorites_count + ?, 0) WHERE id = ?",
            (delta, question_id),
        )
    return int(session.query_value("SELECT favorites_count FROM questions WHERE id = ?", (question_id,), default=0) or 0)


# ---------------------------------------------------------------- 点赞
def like(session: Session, question_id: int, user_id: int) -> Dict[str, Any]:
    """点赞问题（幂等）。"""
    cursor = session.execute(
        "INSERT OR IGNORE INTO question_likes (question_id, user_id, created_at) VALUES (?, ?, ?)",
        (question_id, user_id, utc_now_iso()),
    )
    if cursor.rowcount:
        session.execute("UPDATE questions SET likes_count = likes_count + 1 WHERE id = ?", (question_id,))
    count = int(session.query_value("SELECT likes_count FROM questions WHERE id = ?", (question_id,), default=0) or 0)
    return {"liked": True, "likes_count": count}


def unlike(session: Session, question_id: int, user_id: int) -> Dict[str, Any]:
    """取消点赞（幂等）。"""
    cursor = session.execute(
        "DELETE FROM question_likes WHERE question_id = ? AND user_id = ?", (question_id, user_id)
    )
    if cursor.rowcount:
        session.execute(
            "UPDATE questions SET likes_count = MAX(likes_count - 1, 0) WHERE id = ?", (question_id,)
        )
    count = int(session.query_value("SELECT likes_count FROM questions WHERE id = ?", (question_id,), default=0) or 0)
    return {"liked": False, "likes_count": count}


def is_liked(session: Session, question_id: int, user_id: int) -> bool:
    return session.exists(
        "SELECT 1 FROM question_likes WHERE question_id = ? AND user_id = ?", (question_id, user_id)
    )


# ---------------------------------------------------------------- 标签
def tags_for(session: Session, question_id: int) -> List[str]:
    rows = session.query_all(
        """
        SELECT t.name AS name
        FROM question_tags qt
        JOIN tags t ON t.id = qt.tag_id
        WHERE qt.question_id = ?
        ORDER BY t.name ASC
        """,
        (question_id,),
    )
    return [row["name"] for row in rows]


def tags_for_many(session: Session, question_ids: Sequence[int]) -> Dict[int, List[str]]:
    """批量取标签，避免列表页 N+1 查询。"""
    if not question_ids:
        return {}
    placeholders = ", ".join("?" for _ in question_ids)
    rows = session.query_all(
        f"""
        SELECT qt.question_id AS question_id, t.name AS name
        FROM question_tags qt
        JOIN tags t ON t.id = qt.tag_id
        WHERE qt.question_id IN ({placeholders})
        ORDER BY t.name ASC
        """,
        list(question_ids),
    )
    result: Dict[int, List[str]] = {}
    for row in rows:
        result.setdefault(int(row["question_id"]), []).append(row["name"])
    return result


def set_tags(session: Session, question_id: int, tags: Sequence[str]) -> None:
    """覆盖式设置标签。"""
    session.execute("DELETE FROM question_tags WHERE question_id = ?", (question_id,))
    for name in tags:
        session.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (name,))
        tag_id = session.query_value("SELECT id FROM tags WHERE name = ? COLLATE NOCASE", (name,))
        if tag_id is None:
            continue
        session.execute(
            "INSERT OR IGNORE INTO question_tags (question_id, tag_id) VALUES (?, ?)",
            (question_id, int(tag_id)),
        )


def popular_tags(session: Session, limit: int = 20) -> List[Dict[str, Any]]:
    return session.query_all(
        """
        SELECT t.name AS name, COUNT(qt.question_id) AS questions_count
        FROM tags t
        JOIN question_tags qt ON qt.tag_id = t.id
        GROUP BY t.id
        ORDER BY questions_count DESC, t.name ASC
        LIMIT ?
        """,
        (limit,),
    )
