"""注册、登录、个人资料与密码。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import CurrentUserDep, SettingsDep, SessionDep
from app.core.config import Settings
from app.db.database import Session
from app.schemas.auth import LoginRequest, LoginResponse, PasswordChangeRequest, RegisterRequest
from app.schemas.common import ERROR_RESPONSES, MessageResponse
from app.schemas.user import UserMe, UserUpdateRequest
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post(
    "/register",
    response_model=LoginResponse,
    status_code=status.HTTP_201_CREATED,
    summary="注册",
    description="注册成功后直接返回访问令牌，前端无需再次调用登录接口。用户名与邮箱均不可重复。",
    responses=ERROR_RESPONSES,
)
def register(
    payload: RegisterRequest,
    session: SessionDep,
    settings: SettingsDep,
) -> LoginResponse:
    return auth_service.register(session, payload, settings)


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="登录",
    description="identifier / username / email 三选一，配合 password 使用。",
    responses=ERROR_RESPONSES,
)
def login(
    payload: LoginRequest,
    session: SessionDep,
    settings: SettingsDep,
) -> LoginResponse:
    return auth_service.login(session, payload, settings)


@router.get(
    "/me",
    response_model=UserMe,
    summary="获取当前登录用户",
    responses=ERROR_RESPONSES,
)
def read_me(user: CurrentUserDep, session: SessionDep) -> UserMe:
    return auth_service.get_me(session, user.id)


@router.patch(
    "/me",
    response_model=UserMe,
    summary="更新个人资料",
    description="只允许修改昵称、个人简介与头像地址，未传字段保持不变。",
    responses=ERROR_RESPONSES,
)
def update_me(
    payload: UserUpdateRequest,
    user: CurrentUserDep,
    session: SessionDep,
) -> UserMe:
    changes = payload.model_dump(exclude_unset=True)
    return auth_service.update_me(session, user.id, changes)


@router.put(
    "/password",
    response_model=MessageResponse,
    summary="修改密码",
    description="需要提供当前密码。注意：令牌是无状态的，修改密码不会让已签发的令牌立即失效。",
    responses=ERROR_RESPONSES,
)
def change_password(
    payload: PasswordChangeRequest,
    user: CurrentUserDep,
    session: SessionDep,
) -> MessageResponse:
    auth_service.change_password(session, user.id, payload)
    return MessageResponse(message="密码修改成功，请使用新密码重新登录")
