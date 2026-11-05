"""写入演示数据，方便前端联调。

用法（在 backend 目录下执行）：
    python scripts/seed_demo.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.db.database import open_database  # noqa: E402
from app.db.migrations import apply_migrations  # noqa: E402
from app.db.seeds import DEMO_PASSWORD, DEMO_USERS, seed_demo_data  # noqa: E402


def main() -> int:
    settings = get_settings()
    database = open_database(settings.database_url)
    try:
        apply_migrations(database)
        result = seed_demo_data(database)
    finally:
        database.close()

    if result.get("skipped"):
        print(f"跳过：{result.get('reason')}")
        return 0

    print("演示数据写入完成：")
    print(f"  用户：{result['users']} 个，密码统一为 {DEMO_PASSWORD}")
    for item in DEMO_USERS:
        print(f"    - {item['username']}（{item['nickname']}）")
    print(f"  问题：{result['questions']} 条")
    print(f"  回答：{result['answers']} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
