"""数据库结构版本管理。

每条迁移只执行一次，执行记录写入 schema_migrations 表。
新增表 / 字段时，请在 MIGRATIONS 末尾追加一条，不要把已有条目改掉。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from app.core.utils import utc_now_iso
from app.db.database import BaseDatabase
from app.db.dialects import POSTGRES, SQLITE

BASE_SCHEMA_STATEMENTS: Tuple[str, ...] = (
    # ---------- 用户 ----------
    """
    CREATE TABLE IF NOT EXISTS users (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        username      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
        email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
        password_hash TEXT    NOT NULL,
        nickname      TEXT,
        role          TEXT    NOT NULL DEFAULT 'student',
        bio           TEXT,
        avatar_url    TEXT,
        is_active     INTEGER NOT NULL DEFAULT 1,
        created_at    TEXT    NOT NULL,
        updated_at    TEXT    NOT NULL,
        CHECK (role IN ('student', 'admin'))
    )
    """,
    # ---------- 分类 ----------
    """
    CREATE TABLE IF NOT EXISTS categories (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        slug        TEXT    NOT NULL UNIQUE,
        name        TEXT    NOT NULL UNIQUE,
        description TEXT,
        sort_order  INTEGER NOT NULL DEFAULT 0
    )
    """,
    # ---------- 问题 ----------
    """
    CREATE TABLE IF NOT EXISTS questions (
        id                 INTEGER PRIMARY KEY AUTOINCREMENT,
        author_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        category_id        INTEGER REFERENCES categories(id) ON DELETE SET NULL,
        title              TEXT    NOT NULL,
        content            TEXT    NOT NULL,
        views_count        INTEGER NOT NULL DEFAULT 0,
        answers_count      INTEGER NOT NULL DEFAULT 0,
        likes_count        INTEGER NOT NULL DEFAULT 0,
        favorites_count    INTEGER NOT NULL DEFAULT 0,
        is_solved          INTEGER NOT NULL DEFAULT 0,
        accepted_answer_id INTEGER REFERENCES answers(id) ON DELETE SET NULL,
        created_at         TEXT    NOT NULL,
        updated_at         TEXT    NOT NULL
    )
    """,
    # ---------- 回答 ----------
    """
    CREATE TABLE IF NOT EXISTS answers (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
        author_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        content         TEXT    NOT NULL,
        likes_count     INTEGER NOT NULL DEFAULT 0,
        favorites_count INTEGER NOT NULL DEFAULT 0,
        is_accepted     INTEGER NOT NULL DEFAULT 0,
        created_at  TEXT    NOT NULL,
        updated_at  TEXT    NOT NULL
    )
    """,
    # ---------- 标签 ----------
    """
    CREATE TABLE IF NOT EXISTS tags (
        id   INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE COLLATE NOCASE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS question_tags (
        question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
        tag_id      INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
        PRIMARY KEY (question_id, tag_id)
    )
    """,
    # ---------- 点赞 ----------
    """
    CREATE TABLE IF NOT EXISTS question_likes (
        question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
        user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        created_at  TEXT    NOT NULL,
        PRIMARY KEY (question_id, user_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS answer_likes (
        answer_id  INTEGER NOT NULL REFERENCES answers(id) ON DELETE CASCADE,
        user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        created_at TEXT    NOT NULL,
        PRIMARY KEY (answer_id, user_id)
    )
    """,
    # ---------- 收藏（问题与回答共用一张表） ----------
    """
    CREATE TABLE IF NOT EXISTS favorites (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        target_type TEXT    NOT NULL,
        target_id   INTEGER NOT NULL,
        created_at  TEXT    NOT NULL,
        UNIQUE (user_id, target_type, target_id),
        CHECK (target_type IN ('question', 'answer'))
    )
    """,
    # ---------- 索引 ----------
    "CREATE INDEX IF NOT EXISTS idx_questions_created  ON questions (created_at DESC, id DESC)",
    "CREATE INDEX IF NOT EXISTS idx_questions_category ON questions (category_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_questions_author   ON questions (author_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_questions_solved   ON questions (is_solved, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_questions_hot      ON questions (likes_count DESC, answers_count DESC)",
    "CREATE INDEX IF NOT EXISTS idx_answers_question   ON answers (question_id, created_at ASC)",
    "CREATE INDEX IF NOT EXISTS idx_answers_author     ON answers (author_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_favorites_user     ON favorites (user_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_question_tags_tag  ON question_tags (tag_id)",
)

POSTGRES_SCHEMA_STATEMENTS: Tuple[str, ...] = (
    # ---------- 用户 ----------
    """
    CREATE TABLE IF NOT EXISTS users (
        id            INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        username      TEXT    NOT NULL,
        email         TEXT    NOT NULL,
        password_hash TEXT    NOT NULL,
        nickname      TEXT,
        role          TEXT    NOT NULL DEFAULT 'student',
        bio           TEXT,
        avatar_url    TEXT,
        is_active     INTEGER NOT NULL DEFAULT 1,
        created_at    TEXT    NOT NULL,
        updated_at    TEXT    NOT NULL,
        CHECK (role IN ('student', 'admin'))
    )
    """,
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_username_lower ON users (lower(username))",
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email_lower    ON users (lower(email))",
    # ---------- 分类 ----------
    """
    CREATE TABLE IF NOT EXISTS categories (
        id          INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        slug        TEXT    NOT NULL UNIQUE,
        name        TEXT    NOT NULL UNIQUE,
        description TEXT,
        sort_order  INTEGER NOT NULL DEFAULT 0
    )
    """,
    # ---------- 问题（先不带采纳外键，等 answers 建好后再补） ----------
    """
    CREATE TABLE IF NOT EXISTS questions (
        id                 INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        author_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        category_id        INTEGER REFERENCES categories(id) ON DELETE SET NULL,
        title              TEXT    NOT NULL,
        content            TEXT    NOT NULL,
        views_count        INTEGER NOT NULL DEFAULT 0,
        answers_count      INTEGER NOT NULL DEFAULT 0,
        likes_count        INTEGER NOT NULL DEFAULT 0,
        favorites_count    INTEGER NOT NULL DEFAULT 0,
        is_solved          INTEGER NOT NULL DEFAULT 0,
        accepted_answer_id INTEGER,
        created_at         TEXT    NOT NULL,
        updated_at         TEXT    NOT NULL
    )
    """,
    # ---------- 回答 ----------
    """
    CREATE TABLE IF NOT EXISTS answers (
        id              INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        question_id     INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
        author_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        content         TEXT    NOT NULL,
        likes_count     INTEGER NOT NULL DEFAULT 0,
        favorites_count INTEGER NOT NULL DEFAULT 0,
        is_accepted     INTEGER NOT NULL DEFAULT 0,
        created_at      TEXT    NOT NULL,
        updated_at      TEXT    NOT NULL
    )
    """,
    # ---------- 采纳回答的循环外键 ----------
    """
    ALTER TABLE questions
        ADD CONSTRAINT fk_questions_accepted_answer
        FOREIGN KEY (accepted_answer_id) REFERENCES answers(id) ON DELETE SET NULL
    """,
    # ---------- 标签 ----------
    """
    CREATE TABLE IF NOT EXISTS tags (
        id   INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        name TEXT NOT NULL
    )
    """,
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_tags_name_lower ON tags (lower(name))",
    """
    CREATE TABLE IF NOT EXISTS question_tags (
        question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
        tag_id      INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
        PRIMARY KEY (question_id, tag_id)
    )
    """,
    # ---------- 点赞 ----------
    """
    CREATE TABLE IF NOT EXISTS question_likes (
        question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
        user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        created_at  TEXT    NOT NULL,
        PRIMARY KEY (question_id, user_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS answer_likes (
        answer_id  INTEGER NOT NULL REFERENCES answers(id) ON DELETE CASCADE,
        user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        created_at TEXT    NOT NULL,
        PRIMARY KEY (answer_id, user_id)
    )
    """,
    # ---------- 收藏 ----------
    """
    CREATE TABLE IF NOT EXISTS favorites (
        id          INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        target_type TEXT    NOT NULL,
        target_id   INTEGER NOT NULL,
        created_at  TEXT    NOT NULL,
        UNIQUE (user_id, target_type, target_id),
        CHECK (target_type IN ('question', 'answer'))
    )
    """,
    # ---------- 索引 ----------
    "CREATE INDEX IF NOT EXISTS idx_questions_created  ON questions (created_at DESC, id DESC)",
    "CREATE INDEX IF NOT EXISTS idx_questions_category ON questions (category_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_questions_author   ON questions (author_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_questions_solved   ON questions (is_solved, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_questions_hot      ON questions (likes_count DESC, answers_count DESC)",
    "CREATE INDEX IF NOT EXISTS idx_answers_question   ON answers (question_id, created_at ASC)",
    "CREATE INDEX IF NOT EXISTS idx_answers_author     ON answers (author_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_favorites_user     ON favorites (user_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_question_tags_tag  ON question_tags (tag_id)",
)

CATEGORY_SEED_STATEMENTS: Tuple[str, ...] = (
    "INSERT OR IGNORE INTO categories (slug, name, description, sort_order) VALUES "
    "('course-study', '课程学习', '专业课程学习与作业答疑', 10)",
    "INSERT OR IGNORE INTO categories (slug, name, description, sort_order) VALUES "
    "('course-selection', '选课经验', '选课建议与课程评价', 20)",
    "INSERT OR IGNORE INTO categories (slug, name, description, sort_order) VALUES "
    "('exam-prep', '考试复习', '考试复习与备考经验', 30)",
    "INSERT OR IGNORE INTO categories (slug, name, description, sort_order) VALUES "
    "('campus-life', '校园生活', '宿舍、食堂与校园设施', 40)",
    "INSERT OR IGNORE INTO categories (slug, name, description, sort_order) VALUES "
    "('admin-process', '办事流程', '证明开具、申请办理等流程', 50)",
    "INSERT OR IGNORE INTO categories (slug, name, description, sort_order) VALUES "
    "('career', '实习就业', '实习、就业与升学经验', 60)",
    "INSERT OR IGNORE INTO categories (slug, name, description, sort_order) VALUES "
    "('clubs', '社团活动', '社团招新与校园活动', 70)",
    "INSERT OR IGNORE INTO categories (slug, name, description, sort_order) VALUES "
    "('resources', '资源分享', '学习资料与校园资源分享', 80)",
    "INSERT OR IGNORE INTO categories (slug, name, description, sort_order) VALUES "
    "('others', '其他', '其它问题与经验分享', 90)",
)


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    statements: Tuple[str, ...]
    # PostgreSQL 的建表语句与 SQLite 差异较大（自增列、大小写不敏感唯一索引、
    # 以及 questions 与 answers 之间的循环外键），因此单独维护一份。
    postgres_statements: Optional[Tuple[str, ...]] = None

    def statements_for(self, dialect: str) -> Tuple[str, ...]:
        if dialect == POSTGRES and self.postgres_statements is not None:
            return self.postgres_statements
        return self.statements


MIGRATIONS: Tuple[Migration, ...] = (
    Migration(
        version=1,
        name="create_core_tables",
        statements=BASE_SCHEMA_STATEMENTS,
        postgres_statements=POSTGRES_SCHEMA_STATEMENTS,
    ),
    Migration(version=2, name="seed_default_categories", statements=CATEGORY_SEED_STATEMENTS),

    Migration(
        version=3,
        name="create_question_view_visits",
        statements=(
            """
            CREATE TABLE IF NOT EXISTS question_view_visits (
                question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
                device_hash TEXT NOT NULL,
                last_counted_at BIGINT NOT NULL,
                PRIMARY KEY (question_id, device_hash)
            )
            """,
        ),
    ),
)
LATEST_VERSION = MIGRATIONS[-1].version


def apply_migrations(database: BaseDatabase) -> List[str]:
    """执行所有未应用的迁移，返回本次应用的迁移名列表。"""
    applied: List[str] = []
    dialect = getattr(database, "dialect", SQLITE)
    with database.session() as session:
        session.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version    INTEGER PRIMARY KEY,
                name       TEXT NOT NULL,
                applied_at TEXT NOT NULL
            )
            """
        )
        done = {
            int(row["version"])
            for row in session.query_all("SELECT version FROM schema_migrations")
        }

    for migration in MIGRATIONS:
        if migration.version in done:
            continue
        with database.session() as session:
            for statement in migration.statements_for(dialect):
                session.execute(statement)
            session.execute(
                "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                (migration.version, migration.name, utc_now_iso()),
            )
        applied.append(f"{migration.version}:{migration.name}")

    return applied
