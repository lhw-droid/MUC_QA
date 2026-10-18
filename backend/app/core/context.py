"""请求上下文中的登录用户。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CurrentUser:
    """通过令牌解析出的当前登录用户。"""

    id: int
    username: str
    role: str = "student"
    is_active: bool = True

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"
