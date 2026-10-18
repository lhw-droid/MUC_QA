"""权限判断的公共逻辑。"""

from __future__ import annotations

from app.core.context import CurrentUser
from app.core.errors import forbidden


def ensure_owner_or_admin(viewer: CurrentUser, owner_id: int, *, target: str = "内容") -> None:
    """只有作者本人或管理员可以修改/删除。"""
    if viewer.id == owner_id or viewer.is_admin:
        return
    raise forbidden(f"只有{target}的作者本人可以执行该操作")


def ensure_can_mark_resolved(viewer: CurrentUser, author_id: int) -> None:
    """采纳回答 / 标记已解决只允许提问者（或管理员）操作。"""
    if viewer.id == author_id or viewer.is_admin:
        return
    raise forbidden("只有提问者本人可以标记解决状态或采纳回答")
