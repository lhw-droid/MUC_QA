"""用户表读写。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from app.core.errors import conflict
from app.core.utils import utc_now_iso
from app.db.database import IntegrityError, Session

USER_COLUMNS = (
    "id, username, email, nickname, role, bio, avatar_url, is_active, created_at, updated_at"
)

# 口令散列只在登录校验时读取，绝不进入任何公开输出。
USER_COLUMNS_WITH_SECRET = f"{USER_COLUMNS}, password_hash"

# 允许通过 update_profile 修改的字段白名单
PROFILE_FIELDS = ("nickname", "bio", "avatar_url")


def _duplicate_message(error: IntegrityError) -> str:
    """SQLite 报 users.username，PostgreSQL 报 uq_users_username_lower，这里都能识别。"""
    text = str(error).lower()
    if "username" in text:
        return "该用户名已被注册"
    if "email" in text:
        return "该邮箱已被注册"
    return "用户信息已存在"


def create(
    session: Session,
    *,
    username: str,
    email: str,
    password_hash: str,
    nickname: Optional[str] = None,
    role: str = "student",
) -> Dict[str, Any]:
    """创建用户，用户名或邮箱重复时抛出 409。"""
    now = utc_now_iso()
    try:
        user_id = session.insert(
            f"INSERT INTO users (username, email, password_hash, nickname, role, is_active, created_at, updated_at)"
            f" VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
            (username, email, password_hash, nickname or username, role, now, now),
        )
    except IntegrityError as exc:
        raise conflict(_duplicate_message(exc)) from exc
    return get_by_id(session, user_id) or {}


def get_by_id(session: Session, user_id: int) -> Optional[Dict[str, Any]]:
    return session.query_one(f"SELECT {USER_COLUMNS} FROM users WHERE id = ?", (user_id,))


def get_by_username(session: Session, username: str) -> Optional[Dict[str, Any]]:
    return session.query_one(
        f"SELECT {USER_COLUMNS} FROM users WHERE username = ? COLLATE NOCASE", (username,)
    )


def get_by_email(session: Session, email: str) -> Optional[Dict[str, Any]]:
    return session.query_one(
        f"SELECT {USER_COLUMNS} FROM users WHERE email = ? COLLATE NOCASE", (email,)
    )


def get_by_login(session: Session, identifier: str) -> Optional[Dict[str, Any]]:
    """按用户名或邮箱查询（均忽略大小写）。"""
    return session.query_one(
        f"SELECT {USER_COLUMNS_WITH_SECRET} FROM users WHERE username = ? COLLATE NOCASE OR email = ? COLLATE NOCASE",
        (identifier, identifier),
    )


def get_password_hash(session: Session, user_id: int) -> Optional[str]:
    return session.query_value("SELECT password_hash FROM users WHERE id = ?", (user_id,))


def username_exists(session: Session, username: str) -> bool:
    return session.exists("SELECT 1 FROM users WHERE username = ? COLLATE NOCASE", (username,))


def email_exists(session: Session, email: str) -> bool:
    return session.exists("SELECT 1 FROM users WHERE email = ? COLLATE NOCASE", (email,))


def update_profile(session: Session, user_id: int, changes: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """按白名单更新用户资料，未提供的字段保持不变。"""
    updates = {key: value for key, value in changes.items() if key in PROFILE_FIELDS}
    if updates:
        assignments = ", ".join(f"{key} = ?" for key in updates)
        params: List[Any] = list(updates.values())
        params.extend([utc_now_iso(), user_id])
        session.execute(f"UPDATE users SET {assignments}, updated_at = ? WHERE id = ?", params)
    return get_by_id(session, user_id)


def update_password(session: Session, user_id: int, password_hash: str) -> None:
    session.execute(
        "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
        (password_hash, utc_now_iso(), user_id),
    )


def stats(session: Session, user_id: int) -> Dict[str, int]:
    """用户维度的统计信息。"""
    row = session.query_one(
        """
        SELECT
            (SELECT COUNT(*) FROM questions WHERE author_id = ?) AS questions_count,
            (SELECT COUNT(*) FROM answers WHERE author_id = ?) AS answers_count,
            (SELECT COALESCE(SUM(likes_count), 0) FROM questions WHERE author_id = ?) AS question_likes,
            (SELECT COALESCE(SUM(likes_count), 0) FROM answers WHERE author_id = ?) AS answer_likes,
            (SELECT COUNT(*) FROM favorites WHERE user_id = ?) AS favorites_count
        """,
        (user_id, user_id, user_id, user_id, user_id),
    ) or {}
    return {
        "questions_count": int(row.get("questions_count") or 0),
        "answers_count": int(row.get("answers_count") or 0),
        "likes_received": int(row.get("question_likes") or 0) + int(row.get("answer_likes") or 0),
        "favorites_count": int(row.get("favorites_count") or 0),
    }
