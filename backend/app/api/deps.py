"""FastAPI 依赖项：数据库会话、当前登录用户、权限校验。"""

from __future__ import annotations

from typing import Annotated, Iterator, Optional

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.context import CurrentUser
from app.core.errors import forbidden, unauthorized
from app.core.tokens import TokenError, decode_access_token
from app.db.database import BaseDatabase, Session
from app.services import auth_service

AUTH_HEADER = "Authorization"
BEARER_PREFIX = "bearer"

# 声明 Bearer 安全方案：Swagger UI（/docs）右上角会出现 Authorize 按钮
bearer_scheme = HTTPBearer(
    auto_error=False,
    description=(
        "登录 / 注册接口返回的 access_token。"
        "点击右上角 Authorize 填入后，需要登录的接口会自动带上该令牌。"
    ),
)


def get_database(request: Request) -> BaseDatabase:
    """取出应用启动时创建的数据库对象（SQLite 或 PostgreSQL）。"""
    database = getattr(request.app.state, "database", None)
    if database is None:  # pragma: no cover - 正常启动流程不会走到这里
        raise RuntimeError("数据库尚未初始化，请确认应用通过 create_app() 启动")
    return database


def get_session(request: Request) -> Iterator[Session]:
    """每个请求一个事务：正常返回自动提交，抛异常自动回滚。"""
    database = get_database(request)
    with database.session() as session:
        yield session


def get_app_settings() -> Settings:
    return get_settings()


def _bearer_token(request: Request) -> Optional[str]:
    header = request.headers.get(AUTH_HEADER)
    if not header:
        return None
    parts = header.split(None, 1)
    if len(parts) != 2 or parts[0].lower() != BEARER_PREFIX:
        return None
    token = parts[1].strip()
    return token or None


def get_optional_user(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> Optional[CurrentUser]:
    """解析可选的登录用户：未登录或令牌无效时返回 None，不报错。"""
    token = _bearer_token(request)
    if not token:
        return None
    try:
        payload = decode_access_token(token, settings.secret_key)
        user_id = int(payload["sub"])
    except (TokenError, KeyError, TypeError, ValueError):
        return None
    return auth_service.load_current_user(session, user_id)


def get_current_user(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer_scheme)],
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> CurrentUser:
    """必须登录的依赖。

    通过 Depends(bearer_scheme) 声明安全方案，使 /docs 出现 Authorize 按钮；
    解析失败时回退到手工解析请求头，行为与之前完全一致。
    """
    token = credentials.credentials if credentials else _bearer_token(request)
    if not token:
        raise unauthorized("请先登录后再操作")
    try:
        payload = decode_access_token(token, settings.secret_key)
        user_id = int(payload["sub"])
    except (TokenError, KeyError, TypeError, ValueError) as exc:
        raise unauthorized(f"登录状态无效或已过期：{exc}") from exc

    user = auth_service.load_current_user(session, user_id)
    if user is None:
        raise unauthorized("账号不存在或已被删除")
    if not user.is_active:
        raise forbidden("该账号已被停用，请联系管理员")
    return user


def require_admin(user: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
    """需要管理员权限的依赖。"""
    if not user.is_admin:
        raise forbidden("该操作需要管理员权限")
    return user


SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]
CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]
OptionalUserDep = Annotated[Optional[CurrentUser], Depends(get_optional_user)]
AdminUserDep = Annotated[CurrentUser, Depends(require_admin)]
