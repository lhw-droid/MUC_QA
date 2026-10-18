"""通用小工具：时间、LIKE 转义、标签规范化。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

MAX_TAGS_PER_QUESTION = 5
MAX_TAG_LENGTH = 20
CONTENT_PREVIEW_LENGTH = 120


def utc_now() -> datetime:
    """当前 UTC 时间（带时区）。"""
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    """当前 UTC 时间的 ISO-8601 字符串，数据库统一使用该格式存储时间。"""
    return utc_now().isoformat(timespec="microseconds")


def escape_like(value: str) -> str:
    """转义 SQL LIKE 中的通配符，避免用户输入被当成通配符。"""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def make_like_pattern(keyword: str) -> str:
    """把关键词包装成 LIKE 模式串，需配合 LIKE ... ESCAPE '\\' 使用。"""
    return f"%{escape_like(keyword.strip())}%"


def normalize_tags(raw: Optional[Iterable[Any]]) -> List[str]:
    """规范化标签：去空、去 #、大小写去重、限制数量与长度。"""
    if not raw:
        return []
    normalized: List[str] = []
    seen = set()
    for item in raw:
        if item is None:
            continue
        text = str(item).strip().lstrip("#").strip()
        if not text:
            continue
        if len(text) > MAX_TAG_LENGTH:
            raise ValueError(f"单个标签长度不能超过 {MAX_TAG_LENGTH} 个字符：{text}")
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        normalized.append(text)
    if len(normalized) > MAX_TAGS_PER_QUESTION:
        raise ValueError(f"最多只能添加 {MAX_TAGS_PER_QUESTION} 个标签")
    return normalized


def content_preview(content: Optional[str], length: int = CONTENT_PREVIEW_LENGTH) -> str:
    """生成列表页使用的正文摘要。"""
    text = (content or "").strip().replace("\r\n", "\n")
    if len(text) <= length:
        return text
    return text[:length] + "…"


def clean_optional_text(value: Optional[str]) -> Optional[str]:
    """把空白字符串归一化为 None。"""
    if value is None:
        return None
    text = value.strip()
    return text or None


def only_keys(source: Dict[str, Any], allowed: Iterable[str]) -> Dict[str, Any]:
    """从字典中挑出允许的字段，用于构造安全的白名单更新。"""
    keys = set(allowed)
    return {key: value for key, value in source.items() if key in keys}
