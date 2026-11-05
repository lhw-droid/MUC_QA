"""数据库方言与适配层测试（不需要真实数据库或网络）。"""

from __future__ import annotations

import unittest
from typing import Any, List, Sequence, Tuple

from app.db import database as db_module
from app.db.database import (
    IntegrityError,
    PostgresDatabase,
    Session,
    SQLiteDatabase,
    open_database,
    resolve_sqlite_path,
)
from app.db.dialects import (
    POSTGRES,
    SQLITE,
    describe_postgres,
    detect_dialect,
    postgres_conninfo,
    translate_sql,
)
from app.db.migrations import MIGRATIONS


class StubCursor:
    def __init__(self, rows: List[Any] | None = None) -> None:
        self._rows = rows or []

    def fetchall(self) -> List[Any]:
        return self._rows

    def fetchone(self) -> Any:
        return self._rows[0] if self._rows else None

    @property
    def lastrowid(self) -> int:  # pragma: no cover - 仅 SQLite 分支使用
        return 1


class StubConnection:
    """记录被执行 SQL 的假连接，用于验证方言翻译结果。"""

    def __init__(self, rows: List[Any] | None = None) -> None:
        self.statements: List[Tuple[str, Tuple[Any, ...]]] = []
        self._rows = rows or []
        self._cursor = StubCursor(self._rows)

    def execute(self, sql: str, params: Sequence[Any] = ()) -> StubCursor:
        self.statements.append((sql, tuple(params)))
        return self._cursor


class DialectDetectionTests(unittest.TestCase):
    def test_sqlite_urls(self) -> None:
        self.assertEqual(detect_dialect("sqlite:///data/muc_qa.db"), SQLITE)
        self.assertEqual(detect_dialect("sqlite:///:memory:"), SQLITE)
        self.assertEqual(detect_dialect("C:/tmp/plain.db"), SQLITE)

    def test_postgres_urls(self) -> None:
        self.assertEqual(detect_dialect("postgresql://u:p@localhost:5432/db"), POSTGRES)
        self.assertEqual(detect_dialect("postgres://u:p@localhost/db"), POSTGRES)

    def test_unknown_scheme_is_rejected(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            detect_dialect("mysql://u:p@localhost/db")
        self.assertIn("mysql", str(ctx.exception))

    def test_conninfo_normalisation(self) -> None:
        self.assertEqual(
            postgres_conninfo("postgres://u:p@h:5432/db"),
            "postgresql://u:p@h:5432/db",
        )
        self.assertEqual(
            postgres_conninfo("postgresql://u:p@h/db"),
            "postgresql://u:p@h/db",
        )

    def test_describe_hides_password(self) -> None:
        text = describe_postgres("postgresql://user:secret@db.example.com:5433/muc_qa")
        self.assertEqual(text, "db.example.com:5433/muc_qa")
        self.assertNotIn("secret", text)


class SqlTranslationTests(unittest.TestCase):
    def test_placeholders(self) -> None:
        self.assertEqual(
            translate_sql("SELECT id FROM users WHERE id = ?"),
            "SELECT id FROM users WHERE id = %s",
        )

    def test_placeholders_skip_quoted_literals(self) -> None:
        sql = "SELECT '?' AS marker, id FROM users WHERE id = ?"
        self.assertEqual(
            translate_sql(sql),
            "SELECT '?' AS marker, id FROM users WHERE id = %s",
        )

    def test_collate_nocase_on_column(self) -> None:
        self.assertEqual(
            translate_sql("SELECT id FROM users WHERE username = ? COLLATE NOCASE"),
            "SELECT id FROM users WHERE lower(username) = lower(%s)",
        )

    def test_collate_nocase_with_alias(self) -> None:
        self.assertEqual(
            translate_sql("SELECT 1 FROM tags t WHERE t.name = ? COLLATE NOCASE"),
            "SELECT 1 FROM tags t WHERE lower(t.name) = lower(%s)",
        )

    def test_insert_or_ignore(self) -> None:
        self.assertEqual(
            translate_sql("INSERT OR IGNORE INTO tags (name) VALUES (?)"),
            "INSERT INTO tags (name) VALUES (%s) ON CONFLICT DO NOTHING",
        )

    def test_insert_or_ignore_with_semicolon(self) -> None:
        self.assertEqual(
            translate_sql("INSERT OR IGNORE INTO tags (name) VALUES (?);"),
            "INSERT INTO tags (name) VALUES (%s) ON CONFLICT DO NOTHING",
        )

    def test_plain_insert_untouched(self) -> None:
        sql = "INSERT INTO users (username) VALUES (?)"
        self.assertEqual(translate_sql(sql), "INSERT INTO users (username) VALUES (%s)")


class SessionDialectTests(unittest.TestCase):
    def test_sqlite_session_keeps_sql(self) -> None:
        connection = StubConnection()
        session = Session(connection, dialect=SQLITE)
        session.query_all("SELECT id FROM users WHERE username = ? COLLATE NOCASE", ("a",))
        self.assertEqual(
            connection.statements[0][0],
            "SELECT id FROM users WHERE username = ? COLLATE NOCASE",
        )

    def test_postgres_session_translates(self) -> None:
        connection = StubConnection()
        session = Session(connection, dialect=POSTGRES)
        session.query_all("SELECT id FROM users WHERE username = ? COLLATE NOCASE", ("a",))
        self.assertEqual(
            connection.statements[0][0],
            "SELECT id FROM users WHERE lower(username) = lower(%s)",
        )

    def test_postgres_insert_appends_returning(self) -> None:
        connection = StubConnection(rows=[{"id": 7}])
        session = Session(connection, dialect=POSTGRES)
        new_id = session.insert("INSERT INTO tags (name) VALUES (?)", ("python",))
        self.assertEqual(new_id, 7)
        self.assertEqual(
            connection.statements[0][0],
            "INSERT INTO tags (name) VALUES (%s) RETURNING id",
        )

    def test_postgres_query_value_reads_dict_rows(self) -> None:
        connection = StubConnection(rows=[{"count": 3}])
        session = Session(connection, dialect=POSTGRES)
        self.assertEqual(session.query_value("SELECT COUNT(*) AS count FROM tags"), 3)


class PostgresSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tables = MIGRATIONS[0].statements_for(POSTGRES)
        cls.sqlite_tables = MIGRATIONS[0].statements_for(SQLITE)
        cls.joined = "\n".join(cls.tables)

    def test_no_sqlite_only_syntax(self) -> None:
        self.assertNotIn("AUTOINCREMENT", self.joined.upper())
        self.assertNotIn("COLLATE NOCASE", self.joined.upper())
        self.assertNotIn("INSERT OR IGNORE", self.joined.upper())

    def test_identity_primary_keys(self) -> None:
        self.assertIn("GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY", self.joined)
        self.assertEqual(self.joined.count("GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY"), 6)

    def test_case_insensitive_unique_indexes(self) -> None:
        self.assertIn("uq_users_username_lower ON users (lower(username))", self.joined)
        self.assertIn("uq_users_email_lower", self.joined)
        self.assertIn("uq_tags_name_lower ON tags (lower(name))", self.joined)

    def test_accepted_answer_fk_added_after_answers(self) -> None:
        answers_at = self.joined.find("CREATE TABLE IF NOT EXISTS answers")
        alter_at = self.joined.find("fk_questions_accepted_answer")
        self.assertGreater(answers_at, -1)
        self.assertGreater(alter_at, answers_at)

    def test_categories_seed_is_portable(self) -> None:
        seeds = "\n".join(MIGRATIONS[1].statements_for(POSTGRES))
        self.assertIn("INSERT OR IGNORE INTO categories", seeds)


class DatabaseFactoryTests(unittest.TestCase):
    def test_sqlite_factory(self) -> None:
        database = open_database("sqlite:///:memory:")
        self.assertIsInstance(database, SQLiteDatabase)
        self.assertEqual(database.describe()[0], "sqlite")
        database.close()

    def test_sqlite_memory_path(self) -> None:
        self.assertIsNone(resolve_sqlite_path("sqlite:///:memory:"))

    def test_postgres_factory_requires_driver(self) -> None:
        original = db_module.psycopg
        try:
            db_module.psycopg = None
            with self.assertRaises(RuntimeError) as ctx:
                open_database("postgresql://u:p@localhost:5432/muc_qa")
            self.assertIn("psycopg", str(ctx.exception))
        finally:
            db_module.psycopg = original

    def test_postgres_factory_when_driver_available(self) -> None:
        if db_module.psycopg is None:
            self.skipTest("未安装 psycopg，跳过")
        database = open_database("postgresql://u:p@localhost:5432/muc_qa")
        self.assertIsInstance(database, PostgresDatabase)
        self.assertEqual(database.describe(), ("postgres", "localhost:5432/muc_qa"))


class IntegrityErrorTests(unittest.TestCase):
    def test_custom_error_keeps_original(self) -> None:
        cause = ValueError("boom")
        error = IntegrityError("duplicate", original=cause)
        self.assertEqual(str(error), "duplicate")
        self.assertIs(error.original, cause)


if __name__ == "__main__":
    unittest.main()