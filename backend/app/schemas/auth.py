"""注册 / 登录相关模型。"""

from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.security import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH, validate_password_strength
from app.schemas.user import UserMe

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,20}$")
EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
RESERVED_USERNAMES = {"me", "root", "system", "anonymous", "mucqa", "null", "undefined"}


def normalize_username(value: str) -> str:
    username = (value or "").strip()
    if not USERNAME_PATTERN.match(username):
        raise ValueError("用户名需为 3-20 位的字母、数字或下划线")
    if username.lower() in RESERVED_USERNAMES:
        raise ValueError("该用户名为系统保留字，请更换")
    return username


def normalize_email(value: str) -> str:
    email = (value or "").strip().lower()
    if not EMAIL_PATTERN.match(email):
        raise ValueError("邮箱格式不正确")
    if len(email) > 120:
        raise ValueError("邮箱长度不能超过 120 个字符")
    return email


class RegisterRequest(BaseModel):
    """注册请求。"""

    username: str = Field(description="用户名：3-20 位字母 / 数字 / 下划线")
    email: str = Field(description="常用邮箱")
    password: str = Field(
        min_length=PASSWORD_MIN_LENGTH,
        max_length=PASSWORD_MAX_LENGTH,
        description="至少 8 位，且同时包含字母和数字",
    )
    nickname: Optional[str] = Field(default=None, max_length=30)

    @field_validator("username")
    @classmethod
    def _check_username(cls, value: str) -> str:
        return normalize_username(value)

    @field_validator("email")
    @classmethod
    def _check_email(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("password")
    @classmethod
    def _check_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @field_validator("nickname")
    @classmethod
    def _check_nickname(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        text = value.strip()
        return text or None


class LoginRequest(BaseModel):
    """登录请求：identifier / username / email 三选一即可。"""

    identifier: Optional[str] = Field(default=None, description="用户名或邮箱")
    username: Optional[str] = Field(default=None, description="用户名（与 identifier 二选一）")
    email: Optional[str] = Field(default=None, description="邮箱（与 identifier 二选一）")
    password: str = Field(description="登录密码")

    @model_validator(mode="after")
    def _ensure_identifier(self) -> "LoginRequest":
        if not self.login_identifier:
            raise ValueError("请提供 identifier、username 或 email 之一")
        return self

    @property
    def login_identifier(self) -> str:
        return (self.identifier or self.username or self.email or "").strip()


class LoginResponse(BaseModel):
    """登录成功响应。"""

    access_token: str
    token_type: str = "Bearer"
    expires_in: int = Field(description="访问令牌有效期（秒）")
    user: UserMe


class PasswordChangeRequest(BaseModel):
    """修改密码请求。"""

    old_password: str = Field(description="当前密码")
    new_password: str = Field(
        min_length=PASSWORD_MIN_LENGTH,
        max_length=PASSWORD_MAX_LENGTH,
        description="新密码：至少 8 位，且同时包含字母和数字",
    )

    @field_validator("new_password")
    @classmethod
    def _check_new_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @model_validator(mode="after")
    def _ensure_different(self) -> "PasswordChangeRequest":
        if self.old_password == self.new_password:
            raise ValueError("新密码不能与当前密码相同")
        return self
