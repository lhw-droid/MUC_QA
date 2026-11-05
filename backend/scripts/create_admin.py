"""创建 / 重置管理员账号。

用法（在 backend 目录下执行）：
    python scripts/create_admin.py --username admin --email admin@example.com
    python scripts/create_admin.py --username admin --password MyPass12345
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.core.security import generate_password, hash_password  # noqa: E402
from app.db.database import open_database  # noqa: E402
from app.db.migrations import apply_migrations  # noqa: E402
from app.repositories import users as users_repo  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="创建 MUC_QA 管理员账号")
    parser.add_argument("--username", required=True, help="管理员用户名")
    parser.add_argument("--email", default=None, help="邮箱，默认 <username>@example.com")
    parser.add_argument("--password", default=None, help="密码，不传则自动生成并打印")
    parser.add_argument("--database-url", default=None, help="覆盖 MUC_QA_DATABASE_URL")
    parser.add_argument("--reset-password", action="store_true", help="账号已存在时重置密码")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    settings = get_settings()
    database = open_database(args.database_url or settings.database_url)
    apply_migrations(database)

    password = args.password or generate_password(14)
    try:
        password_hash = hash_password(password)
    except ValueError as exc:
        print(f"密码不符合要求：{exc}")
        return 1

    try:
        with database.session() as session:
            existing = users_repo.get_by_username(session, args.username)
            if existing:
                if not args.reset_password:
                    print(f"用户 {args.username} 已存在。如需重置密码请加 --reset-password")
                    return 1
                users_repo.update_password(session, int(existing["id"]), password_hash)
                print(f"已重置管理员 {args.username} 的密码：{password}")
                return 0

            users_repo.create(
                session,
                username=args.username,
                email=args.email or f"{args.username}@example.com",
                password_hash=password_hash,
                nickname="系统管理员",
                role="admin",
            )
    finally:
        database.close()

    print(f"管理员账号创建成功：{args.username}")
    print(f"初始密码：{password}")
    print("请登录后尽快修改密码。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
