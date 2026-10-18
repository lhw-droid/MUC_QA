"""数据库访问层：默认 SQLite，可选 PostgreSQL。

设计要点
--------
1. ``Session`` 是唯一的读写入口，业务层只调用 ``execute`` / ``query_*`` / ``insert``；
2. 采用「每线程一个连接」，适配 FastAPI 同步路由所使用的线程池；
3. 事务边界由 ``session()`` 统一提供，支持嵌套（内层复用外层事务，仅最外层提交 / 回滚）；
4. SQLite 默认开启外键约束、WAL 日志与 busy_timeout；
5. PostgreSQL 使用 psycopg 3，SQL 由 ``app.db.dialects`` 在运行期翻译，
   因此仓储层只维护一套 SQL。

连接地址示例
------------
    sqlite:///data/muc_qa.db
    sqlite:///:memory:
    postgresql://muc_qa:password@localhost:5432/muc_qa
"""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

from app.core.config import BACKEND_DIR
from app.db.dialects import (
    POSTGRES,
    SQLITE,
    describe_postgres,
    detect_dialect,
    postgres_conninfo,
    translate_sql,
)

try:  # psycopg 是可选依赖，只有使用 PostgreSQL 时才需要安装
    import psycopg
    from psycopg.rows import dict_row
except Exception:  # pragma: no cover - 未安装驱动时走 SQLite
    psycopg = None
    dict_row = None

SUPPORTED_SCHEMES = (SQLITE, POSTGRES)
SQLITE_PREFIX_3 = "sqlite:///"
SQLITE_PREFIX_2 = "sqlite://"

PSYCOPG_HINT = (
    "未检测到 PostgreSQL 驱动 psycopg。请先安装：\n"
    '    pip install "psycopg[binary]>=3.1"\n'
    "或直接安装本项目的 PostgreSQL 依赖：\n"
    "    pip install -r requirements-postgres.txt"
)


class IntegrityError(Exception):
    """跨数据库统一的完整性错误（唯一约束、外键约束等）。

    业务层只捕获这个异常，不必关心底层是 sqlite3 还是 psycopg。
    """

    def __init__(self, message: str, *, original: Optional[BaseException] = None) -> None:
        super().__init__(message)
        self.original = original


def _is_integrity_error(exc: BaseException) -> bool:
    if isinstance(exc, sqlite3.IntegrityError):
        return True
    if psycopg is not None and isinstance(exc, psycopg.errors.IntegrityError):
        return True
    return False


def resolve_sqlite_path(url: str) -> Optional[Path]:
    """解析 SQLite 地址，返回文件路径；内存库返回 None。

    支持：
      sqlite:///data/muc_qa.db      -> backend/data/muc_qa.db（相对路径以 backend 为基准）
      sqlite:///C:/abs/path.db      -> 绝对路径
      sqlite:///:memory:            -> 内存数据库（返回 None）
      直接给文件路径                  -> 按路径处理
    """
    if not url or not isinstance(url, str):
        raise ValueError("数据库地址不能为空")

    if "://" in url:
        scheme = url.split("://", 1)[0].lower()
        if scheme not in ("sqlite", "sqlite3"):
            raise ValueError(f"resolve_sqlite_path 只处理 sqlite 地址，收到的是 {scheme!r}")

    if url.startswith(SQLITE_PREFIX_3):
        raw = url[len(SQLITE_PREFIX_3):]
    elif url.startswith(SQLITE_PREFIX_2):
        raw = url[len(SQLITE_PREFIX_2):].lstrip("/")
    else:
        raw = url

    if raw in {"", ":memory:", "/:memory:", "file::memory:"}:
        return None

    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = BACKEND_DIR / candidate
    return candidate


def _first_value(row: Any) -> Any:
    """兼容 sqlite3.Row 与 psycopg 返回的 dict 行。"""
    if row is None:
        return None
    if isinstance(row, dict):
        return next(iter(row.values()), None)
    return row[0]


class Session:
    """一次请求内使用的数据库会话，封装常用查询方法。"""

    def __init__(self, connection: Any, *, dialect: str = SQLITE, echo: bool = False) -> None:
        self._connection = connection
        self._dialect = dialect
        self._echo = echo

    @property
    def connection(self) -> Any:
        return self._connection

    @property
    def dialect(self) -> str:
        return self._dialect

    # ---------- 内部 ----------
    def _prepare(self, sql: str) -> str:
        return sql if self._dialect == SQLITE else translate_sql(sql)

    def _execute(self, sql: str, params: Sequence[Any] = ()) -> Any:
        statement = self._prepare(sql)
        if self._echo:
            print(f"[SQL] {statement} | {tuple(params)}")
        try:
            return self._connection.execute(statement, tuple(params))
        except BaseException as exc:
            if _is_integrity_error(exc):
                raise IntegrityError(str(exc), original=exc) from exc
            raise

    # ---------- 事务 ----------
    def begin(self) -> None:
        self._connection.execute("BEGIN")

    def commit(self) -> None:
        self._connection.execute("COMMIT")

    def rollback(self) -> None:
        try:
            self._connection.execute("ROLLBACK")
        except Exception:
            pass

    # ---------- 写 ----------
    def execute(self, sql: str, params: Sequence[Any] = ()) -> Any:
        return self._execute(sql, params)

    def executemany(self, sql: str, params: Sequence[Sequence[Any]]) -> Any:
        statement = self._prepare(sql)
        if self._echo:
            print(f"[SQL] {statement} | {len(params)} rows")
        try:
            return self._connection.executemany(statement, params)
        except BaseException as exc:
            if _is_integrity_error(exc):
                raise IntegrityError(str(exc), original=exc) from exc
            raise

    def insert(self, sql: str, params: Sequence[Any] = ()) -> int:
        """执行 INSERT 并返回自增主键。

        SQLite 用 ``cursor.lastrowid``；PostgreSQL 通过追加 ``RETURNING id`` 取回。
        """
        if self._dialect == SQLITE:
            cursor = self._execute(sql, params)
            return int(cursor.lastrowid or 0)

        statement = sql.rstrip().rstrip(";")
        if "returning" not in statement.lower():
            statement = f"{statement} RETURNING id"
        cursor = self._execute(statement, params)
        value = _first_value(cursor.fetchone())
        if value is None:
            raise RuntimeError("INSERT 未返回主键，请检查表是否使用自增 id")
        return int(value)

    # ---------- 读 ----------
    def query_all(self, sql: str, params: Sequence[Any] = ()) -> List[Dict[str, Any]]:
        rows = self._execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def query_one(self, sql: str, params: Sequence[Any] = ()) -> Optional[Dict[str, Any]]:
        row = self._execute(sql, params).fetchone()
        return dict(row) if row is not None else None

    def query_value(self, sql: str, params: Sequence[Any] = (), default: Any = None) -> Any:
        row = self._execute(sql, params).fetchone()
        value = _first_value(row)
        return default if value is None else value

    def exists(self, sql: str, params: Sequence[Any] = ()) -> bool:
        return self._execute(sql, params).fetchone() is not None


class BaseDatabase:
    """数据库对象公共接口。"""

    dialect: str = SQLITE

    def connection(self) -> Any:  # pragma: no cover - 由子类实现
        raise NotImplementedError

    def session(self) -> Iterator[Session]:  # pragma: no cover - 由子类实现
        raise NotImplementedError

    def close(self) -> None:  # pragma: no cover - 由子类实现
        raise NotImplementedError

    def describe(self) -> Tuple[str, str]:  # pragma: no cover - 由子类实现
        raise NotImplementedError

class SQLiteDatabase(BaseDatabase):
    """SQLite 实现（标准库 sqlite3，零配置）。"""

    dialect = SQLITE

    def __init__(self, url: str, *, echo: bool = False) -> None:
        self.url = url
        self.echo = echo
        self.path = resolve_sqlite_path(url)
        self.is_memory = self.path is None
        self._local = threading.local()
        self._connections: List[sqlite3.Connection] = []
        self._lock = threading.Lock()
        self._keeper: Optional[sqlite3.Connection] = None
        if self.is_memory:
            # 内存库必须保留一个连接，否则库会被销毁
            self._keeper = self._new_connection()

    # ---------- 连接管理 ----------
    def _new_connection(self) -> sqlite3.Connection:
        if self.is_memory:
            uri = f"file:muc_qa_mem_{id(self)}?mode=memory&cache=shared"
            connection = sqlite3.connect(uri, uri=True, isolation_level=None, check_same_thread=False)
        else:
            assert self.path is not None
            self.path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(str(self.path), isolation_level=None, check_same_thread=False)

        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        if not self.is_memory:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = NORMAL")

        with self._lock:
            self._connections.append(connection)
        return connection

    def connection(self) -> sqlite3.Connection:
        connection = getattr(self._local, "connection", None)
        if connection is None:
            connection = self._new_connection()
            self._local.connection = connection
        return connection

    @contextmanager
    def session(self) -> Iterator[Session]:
        """事务上下文：正常结束提交，异常回滚。支持嵌套。"""
        connection = self.connection()
        depth = getattr(self._local, "depth", 0)
        session = Session(connection, dialect=SQLITE, echo=self.echo)
        self._local.depth = depth + 1
        if depth == 0:
            session.begin()
        try:
            yield session
        except BaseException:
            if depth == 0:
                session.rollback()
            raise
        else:
            if depth == 0:
                session.commit()
        finally:
            self._local.depth = depth

    def close(self) -> None:
        with self._lock:
            connections = list(self._connections)
            self._connections.clear()
        for connection in connections:
            try:
                connection.close()
            except sqlite3.Error:
                pass
        self._keeper = None
        self._local = threading.local()

    def describe(self) -> Tuple[str, str]:
        if self.is_memory:
            return SQLITE, ":memory:"
        return SQLITE, str(self.path)


# 向后兼容：历史代码（含测试）通过 Database(...) 直接构造 SQLite 库
Database = SQLiteDatabase

class PostgresDatabase(BaseDatabase):
    """PostgreSQL 实现（psycopg 3）。"""

    dialect = POSTGRES

    def __init__(self, url: str, *, echo: bool = False) -> None:
        if psycopg is None:
            raise RuntimeError(PSYCOPG_HINT)
        self.url = url
        self.conninfo = postgres_conninfo(url)
        self.echo = echo
        self._local = threading.local()
        self._connections: List[Any] = []
        self._lock = threading.Lock()

    # ---------- 连接管理 ----------
    def _new_connection(self) -> Any:
        try:
            connection = psycopg.connect(
                self.conninfo,
                autocommit=True,
                row_factory=dict_row,
            )
        except Exception as exc:
            raise RuntimeError(
                f"连接 PostgreSQL 失败（{describe_postgres(self.url)}）：{exc}\n"
                "请检查：数据库服务是否已启动、地址/端口/库名/账号口令是否正确。"
            ) from exc

        with self._lock:
            self._connections.append(connection)
        return connection

    def connection(self) -> Any:
        connection = getattr(self._local, "connection", None)
        if connection is None:
            connection = self._new_connection()
            self._local.connection = connection
        return connection

    @contextmanager
    def session(self) -> Iterator[Session]:
        connection = self.connection()
        depth = getattr(self._local, "depth", 0)
        session = Session(connection, dialect=POSTGRES, echo=self.echo)
        self._local.depth = depth + 1
        if depth == 0:
            session.begin()
        try:
            yield session
        except BaseException:
            if depth == 0:
                session.rollback()
            raise
        else:
            if depth == 0:
                session.commit()
        finally:
            self._local.depth = depth

    def close(self) -> None:
        with self._lock:
            connections = list(self._connections)
            self._connections.clear()
        for connection in connections:
            try:
                connection.close()
            except Exception:
                pass
        self._local = threading.local()

    def describe(self) -> Tuple[str, str]:
        return POSTGRES, describe_postgres(self.url)


def open_database(url: str, *, echo: bool = False) -> BaseDatabase:
    """按连接地址创建数据库对象。

    * ``sqlite:///...``      -> :class:`SQLiteDatabase`
    * ``postgresql://...``   -> :class:`PostgresDatabase`
    """
    dialect = detect_dialect(url)
    if dialect == POSTGRES:
        return PostgresDatabase(url, echo=echo)
    return SQLiteDatabase(url, echo=echo)