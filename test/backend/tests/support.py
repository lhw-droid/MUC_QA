"""同步测试支撑层。

这一层完全不依赖 asyncio / 网络 socket：
直接创建真实的 SQLite 数据库、执行真实的迁移，然后调用服务层与仓储层。
因此在受限环境（禁止本机 socket 连接）里也能完整验证业务逻辑。

面向真实 HTTP / ASGI 的测试见 tests/test_health.py、tests/test_auth.py、tests/test_api_flows.py。
"""

from __future__ import annotations

import shutil
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, Optional, Tuple

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:  # 允许直接 python -m unittest 运行
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.core.context import CurrentUser  # noqa: E402
from app.db.database import Database  # noqa: E402
from app.db.migrations import apply_migrations  # noqa: E402
from app.repositories import users as users_repo  # noqa: E402
from app.schemas.auth import RegisterRequest  # noqa: E402
from app.services import auth_service  # noqa: E402
from tests.fixture import make_run_dir, unique_name  # noqa: E402

TEST_PASSWORD = "Test12345"

TEST_SETTINGS = Settings(
    environment="test",
    debug=False,
    secret_key="core-tests-only-secret-key",
    access_token_expire_minutes=60,
    database_url="sqlite:///:memory:",
    cors_origins=["http://localhost:5173"],
    cors_origin_regex=None,
    default_page_size=20,
    max_page_size=100,
)


class CoreTestCase(unittest.TestCase):
    """服务层 / 仓储层集成测试基类（同步，无需事件循环）。"""

    settings = TEST_SETTINGS
    unique = staticmethod(unique_name)
    database: Database
    run_dir: Path
    database_path: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls.run_dir = make_run_dir()
        cls.database_path = cls.run_dir / "core.db"
        cls.database = Database(f"sqlite:///{cls.database_path.as_posix()}")
        apply_migrations(cls.database)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.database.close()
        shutil.rmtree(cls.run_dir, ignore_errors=True)

    # ---------------------------------------------------------------- 事务
    @contextmanager
    def session(self) -> Iterator[Any]:
        with self.database.session() as session:
            yield session

    # ---------------------------------------------------------------- 数据
    def new_user(
        self, prefix: str = "user", password: str = TEST_PASSWORD
    ) -> Tuple[Dict[str, Any], CurrentUser, str]:
        """注册一个新用户，返回 (信息字典, CurrentUser, token)。"""
        username = unique_name(prefix)
        email = f"{username}@example.com"
        with self.session() as session:
            response = auth_service.register(
                session,
                RegisterRequest(username=username, email=email, password=password),
                self.settings,
            )
        viewer = CurrentUser(
            id=int(response.user.id), username=username, role=response.user.role, is_active=True
        )
        info: Dict[str, Any] = {
            "id": int(response.user.id),
            "username": username,
            "email": email,
            "password": password,
            "token": response.access_token,
            "user": response.user,
        }
        return info, viewer, response.access_token

    def reload_user(self, user_id: int) -> Optional[Dict[str, Any]]:
        with self.session() as session:
            return users_repo.get_by_id(session, user_id)

    def count(self, table: str, where: str = "", params: Tuple[Any, ...] = ()) -> int:
        sql = f"SELECT COUNT(*) FROM {table}" + (f" WHERE {where}" if where else "")
        with self.session() as session:
            return int(session.query_value(sql, params, default=0) or 0)
