"""注册、登录、资料与密码相关业务逻辑。"""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

from app.core.config import Settings
from app.core.context import CurrentUser
from app.core.errors import bad_request, conflict, forbidden, not_found, unauthorized
from app.core.security import hash_password, verify_password
from app.core.tokens import create_access_token
from app.db.database import Session
from app.repositories import users as users_repo
from app.schemas.auth import LoginRequest, LoginResponse, PasswordChangeRequest, RegisterRequest
from app.schemas.user import UserMe, user_me_from_row


@lru_cache(maxsize=1)
def _dummy_password_hash() -> str:
    """用于「用户不存在」时也执行一次哈希校验，避免通过响应时间探测账号是否存在。"""
    return hash_password("DummyPass12345")


def build_login_response(session: Session, user_row: dict, settings: Settings) -> LoginResponse:
    """签发令牌并组装登录响应。"""
    user_id = int(user_row["id"])
    token = create_access_token(
        subject=user_id,
        secret=settings.secret_key,
        expires_in_seconds=settings.access_token_expire_seconds,
        extra_claims={"username": user_row["username"], "role": user_row.get("role", "student")},
    )
    stats = users_repo.stats(session, user_id)
    return LoginResponse(
        access_token=token,
        expires_in=settings.access_token_expire_seconds,
        user=user_me_from_row(user_row, stats),
    )


def register(session: Session, payload: RegisterRequest, settings: Settings) -> LoginResponse:
    """注册并直接返回登录令牌，前端无需再调用一次登录。"""
    if users_repo.username_exists(session, payload.username):
        raise conflict("该用户名已被注册")
    if users_repo.email_exists(session, payload.email):
        raise conflict("该邮箱已被注册")

    user_row = users_repo.create(
        session,
        username=payload.username,
        email=payload.email,
        password_hash=hash_password(payload.password),
        nickname=payload.nickname or payload.username,
        role="student",
    )
    return build_login_response(session, user_row, settings)


def login(session: Session, payload: LoginRequest, settings: Settings) -> LoginResponse:
    """登录校验。用户名/邮箱不存在与密码错误返回同样的提示，避免枚举账号。"""
    identifier = payload.login_identifier
    user_row = users_repo.get_by_login(session, identifier)
    if user_row is None:
        verify_password(payload.password, _dummy_password_hash())
        raise unauthorized("用户名/邮箱或密码不正确")

    if not verify_password(payload.password, user_row["password_hash"]):
        raise unauthorized("用户名/邮箱或密码不正确")

    if not user_row.get("is_active"):
        raise forbidden("该账号已被停用，请联系管理员")

    return build_login_response(session, user_row, settings)


def get_me(session: Session, user_id: int) -> UserMe:
    user_row = users_repo.get_by_id(session, user_id)
    if user_row is None:
        raise not_found("用户不存在")
    return user_me_from_row(user_row, users_repo.stats(session, user_id))


def update_me(session: Session, user_id: int, changes: dict) -> UserMe:
    """更新当前用户资料（仅允许 nickname / bio / avatar_url）。"""
    user_row = users_repo.update_profile(session, user_id, changes)
    if user_row is None:
        raise not_found("用户不存在")
    return user_me_from_row(user_row, users_repo.stats(session, user_id))


def change_password(session: Session, user_id: int, payload: PasswordChangeRequest) -> None:
    stored = users_repo.get_password_hash(session, user_id)
    if stored is None:
        raise not_found("用户不存在")
    if not verify_password(payload.old_password, stored):
        raise bad_request("当前密码不正确", code="invalid_password")
    users_repo.update_password(session, user_id, hash_password(payload.new_password))


def load_current_user(session: Session, user_id: int) -> Optional[CurrentUser]:
    """根据令牌中的用户 ID 载入登录用户。"""
    row = users_repo.get_by_id(session, user_id)
    if row is None:
        return None
    return CurrentUser(
        id=int(row["id"]),
        username=row["username"],
        role=row.get("role", "student"),
        is_active=bool(row.get("is_active", 1)),
    )
