"""数据库方言适配。

业务层只写一套 SQL（SQLite 风格），连接 PostgreSQL 时由本模块在运行期翻译：

* 占位符：      ``?``                      -> ``%s``
* 去重插入：    ``INSERT OR IGNORE INTO``  -> ``INSERT INTO ... ON CONFLICT DO NOTHING``
* 忽略大小写：  ``col = ? COLLATE NOCASE`` -> ``lower(col) = lower(%s)``

这样仓储层不需要为两种数据库各写一份 SQL，方言判断也不会散落到业务代码里。
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

SQLITE = "sqlite"
POSTGRES = "postgres"

_SCHEME_ALIASES = {
    "sqlite": SQLITE,
    "sqlite3": SQLITE,
    "postgres": POSTGRES,
    "postgresql": POSTGRES,
    "psycopg": POSTGRES,
    "psycopg2": POSTGRES,
}

SUPPORTED_SCHEMES = tuple(sorted(_SCHEME_ALIASES))


def detect_dialect(url: str) -> str:
    """根据连接地址判断数据库类型。

    * ``sqlite:///...`` 或直接给文件路径 -> SQLite
    * ``postgresql://...`` / ``postgres://...`` -> PostgreSQL
    """
    if not url or not isinstance(url, str):
        raise ValueError("数据库地址不能为空")
    if "://" not in url:
        return SQLITE

    scheme = url.split("://", 1)[0].strip().lower()
    dialect = _SCHEME_ALIASES.get(scheme)
    if dialect is None:
        raise ValueError(
            f"不支持的数据库地址前缀 {scheme!r}；当前支持：{', '.join(SUPPORTED_SCHEMES)}"
        )
    return dialect


_COLLATE_NOCASE = re.compile(
    r"(?P<column>[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?)"
    r"\s*=\s*\?\s*COLLATE\s+NOCASE",
    re.IGNORECASE,
)

_INSERT_OR_IGNORE = re.compile(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\b", re.IGNORECASE)


def translate_sql(sql: str) -> str:
    """把 SQLite 风格 SQL 改写成 PostgreSQL 可执行的写法。"""
    text = _COLLATE_NOCASE.sub(r"lower(\g<column>) = lower(?)", sql)
    text = _replace_placeholders(text)
    text = _rewrite_insert_or_ignore(text)
    return text


def _replace_placeholders(sql: str) -> str:
    """把 ``?`` 换成 ``%s``，跳过引号内的字符串与标识符。"""
    out = []
    in_single = False
    in_double = False
    for char in sql:
        if char == "'" and not in_double:
            in_single = not in_single
            out.append(char)
        elif char == '"' and not in_single:
            in_double = not in_double
            out.append(char)
        elif char == "?" and not in_single and not in_double:
            out.append("%s")
        else:
            out.append(char)
    return "".join(out)


def _rewrite_insert_or_ignore(sql: str) -> str:
    if not _INSERT_OR_IGNORE.match(sql):
        return sql
    text = _INSERT_OR_IGNORE.sub("INSERT INTO", sql, count=1).rstrip()
    if text.endswith(";"):
        text = text[:-1].rstrip()
    if "on conflict" in text.lower():
        return text
    return f"{text} ON CONFLICT DO NOTHING"


def postgres_conninfo(url: str) -> str:
    """psycopg 直接接受 URL；这里只把 postgres:// 归一化成 postgresql://。"""
    if url.lower().startswith("postgres://"):
        return "postgresql://" + url[len("postgres://"):]
    return url


def describe_postgres(url: str) -> str:
    """返回不含口令的连接描述，用于日志与 /health 输出。"""
    parts = urlsplit(postgres_conninfo(url))
    host = parts.hostname or "localhost"
    port = f":{parts.port}" if parts.port else ""
    database = (parts.path or "/").lstrip("/") or "(default)"
    return f"{host}{port}/{database}"