import hashlib
import hmac
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import jwt
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).with_name(".env"))
DB_PATH = Path(os.getenv("MUC_QA_SQLITE_PATH", Path(__file__).with_name("muc_qa.db")))
SECRET = os.getenv("MUC_QA_SECRET_KEY", "development-only-change-this-secret")
ORIGINS = os.getenv("MUC_QA_CORS_ORIGINS", "http://localhost:5500,http://127.0.0.1:5500").split(",")
app = FastAPI(title="MUC_QA 校园问答平台", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["*"], allow_headers=["*"])
bearer = HTTPBearer(auto_error=False)


@contextmanager
def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
          id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE,
          email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS questions (
          id INTEGER PRIMARY KEY, author_id INTEGER NOT NULL REFERENCES users(id),
          title TEXT NOT NULL, body TEXT NOT NULL, category TEXT NOT NULL,
          is_resolved INTEGER NOT NULL DEFAULT 0, accepted_answer_id INTEGER,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS answers (
          id INTEGER PRIMARY KEY, question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
          author_id INTEGER NOT NULL REFERENCES users(id),
          body TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          source_name TEXT, source_url TEXT, applicable_scope TEXT, information_updated_at TEXT);
        CREATE TABLE IF NOT EXISTS favorites (
          user_id INTEGER NOT NULL REFERENCES users(id),
          question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
          PRIMARY KEY(user_id, question_id));
        CREATE TABLE IF NOT EXISTS likes (
          user_id INTEGER NOT NULL REFERENCES users(id),
          answer_id INTEGER NOT NULL REFERENCES answers(id) ON DELETE CASCADE,
          PRIMARY KEY(user_id, answer_id));
        CREATE TABLE IF NOT EXISTS answer_favorites (
          user_id INTEGER NOT NULL REFERENCES users(id),
          answer_id INTEGER NOT NULL REFERENCES answers(id) ON DELETE CASCADE,
          PRIMARY KEY(user_id, answer_id));
        CREATE TABLE IF NOT EXISTS answer_comments (
          id INTEGER PRIMARY KEY,
          answer_id INTEGER NOT NULL REFERENCES answers(id) ON DELETE CASCADE,
          author_id INTEGER NOT NULL REFERENCES users(id),
          body TEXT NOT NULL,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS idx_questions_category ON questions(category);
        CREATE INDEX IF NOT EXISTS idx_answers_question ON answers(question_id);
        """)
        columns = {item["name"] for item in db.execute("PRAGMA table_info(answers)")}
        for name, definition in {
            "updated_at": "TEXT",
            "source_name": "TEXT",
            "source_url": "TEXT",
            "applicable_scope": "TEXT",
            "information_updated_at": "TEXT",
        }.items():
            if name not in columns:
                db.execute(f"ALTER TABLE answers ADD COLUMN {name} {definition}")
        user_columns = {item["name"] for item in db.execute("PRAGMA table_info(users)")}
        if "avatar" not in user_columns:
            db.execute("ALTER TABLE users ADD COLUMN avatar TEXT")
        db.execute("UPDATE answers SET updated_at=created_at WHERE updated_at IS NULL")


init_db()


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=128)


class Register(Credentials):
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=255)


class QuestionIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=1)
    category: str = Field(min_length=1, max_length=50)


class AnswerIn(BaseModel):
    body: str = Field(min_length=1)
    source_name: Optional[str] = Field(default=None, max_length=120)
    source_url: Optional[str] = Field(default=None, pattern=r"^https?://", max_length=500)
    applicable_scope: Optional[str] = Field(default=None, max_length=120)
    information_updated_at: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=500)


class ProfileUpdate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    avatar: Optional[str] = Field(default=None, max_length=40)


def row(db, sql, params=()):
    result = db.execute(sql, params).fetchone()
    if result is None:
        raise HTTPException(404, "内容不存在")
    return dict(result)


def user(token: Optional[HTTPAuthorizationCredentials] = Depends(bearer)):
    if token is None:
        raise HTTPException(401, "请先登录")
    try:
        uid = int(jwt.decode(token.credentials, SECRET, algorithms=["HS256"])["sub"])
        with connect() as db:
            return row(db, "SELECT id, username, avatar FROM users WHERE id=?", (uid,))
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(401, "登录已失效")


def owned(record, current):
    if record["author_id"] != current["id"]:
        raise HTTPException(403, "只能修改自己的内容")


def question(db, qid):
    return row(db, """SELECT q.*, u.username AS author,
        (SELECT COUNT(*) FROM answers a WHERE a.question_id=q.id) AS answer_count
        FROM questions q JOIN users u ON u.id=q.author_id WHERE q.id=?""", (qid,))


def answer(db, aid):
    item = row(db, """SELECT a.*, u.username AS author,
        (SELECT COUNT(*) FROM likes l WHERE l.answer_id=a.id) AS likes
        FROM answers a JOIN users u ON u.id=a.author_id WHERE a.id=?""", (aid,))
    item["comments"] = [dict(x) for x in db.execute(
        "SELECT c.id, c.body, c.created_at, u.username AS author FROM answer_comments c JOIN users u ON u.id=c.author_id WHERE c.answer_id=? ORDER BY c.id",
        (aid,),
    )]
    return item


@app.get("/api/v1/health")
def health():
    with connect() as db:
        db.execute("SELECT 1")
    return {"status": "ok", "database": "sqlite"}


@app.patch("/api/v1/me")
def update_profile(data: ProfileUpdate, current=Depends(user)):
    with connect() as db:
        try:
            db.execute("UPDATE users SET username=?, avatar=? WHERE id=?", (data.username, data.avatar, current["id"]))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "用户名已存在")
        return {"id": current["id"], "username": data.username, "avatar": data.avatar}


@app.post("/api/v1/auth/register", status_code=201)
def register(data: Register):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", data.password.encode(), salt, 600_000)
    with connect() as db:
        try:
            cur = db.execute("INSERT INTO users(username,email,password_hash) VALUES(?,?,?)",
                             (data.username, data.email, f"{salt.hex()}:{digest.hex()}"))
            return {"id": cur.lastrowid, "username": data.username}
        except sqlite3.IntegrityError:
            raise HTTPException(409, "用户名或邮箱已存在")


@app.post("/api/v1/auth/login")
def login(data: Credentials):
    with connect() as db:
        record = db.execute("SELECT * FROM users WHERE username=?", (data.username,)).fetchone()
    if record is None:
        raise HTTPException(401, "用户名或密码错误")
    salt, digest = record["password_hash"].split(":")
    actual = hashlib.pbkdf2_hmac("sha256", data.password.encode(), bytes.fromhex(salt), 600_000)
    if not hmac.compare_digest(actual, bytes.fromhex(digest)):
        raise HTTPException(401, "用户名或密码错误")
    token = jwt.encode({"sub": str(record["id"]), "exp": datetime.now(timezone.utc) + timedelta(days=7)}, SECRET, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer", "user": {"id": record["id"], "username": record["username"]}}


@app.get("/api/v1/me")
def me(current=Depends(user)):
    return current


@app.get("/api/v1/questions")
def questions(q: str = "", category: str = "", sort: str = Query("newest", pattern="^(newest|oldest|most_answered|hot)$"),
              page: int = Query(1, ge=1), size: int = Query(10, ge=1, le=100)):
    where = "WHERE (q.title LIKE ? OR q.body LIKE ?) AND (?='' OR q.category=?)"
    params = (f"%{q}%", f"%{q}%", category, category)
    order = {"newest": "q.id DESC", "oldest": "q.id ASC", "most_answered": "answer_count DESC, q.id DESC", "hot": "(answer_count * 5 + favorite_count * 2 + like_count * 3) DESC, q.id DESC"}[sort]
    with connect() as db:
        total = db.execute("SELECT COUNT(*) FROM questions q " + where, params).fetchone()[0]
        items = [dict(x) for x in db.execute(f"""SELECT q.*, u.username AS author,
            (SELECT COUNT(*) FROM answers a WHERE a.question_id=q.id) AS answer_count,
            (SELECT COUNT(*) FROM favorites f WHERE f.question_id=q.id) AS favorite_count,
            (SELECT COUNT(*) FROM likes l JOIN answers la ON la.id=l.answer_id WHERE la.question_id=q.id) AS like_count
            FROM questions q JOIN users u ON u.id=q.author_id {where}
            ORDER BY {order} LIMIT ? OFFSET ?""", (*params, size, (page - 1) * size))]
    return {"items": items, "total": total, "page": page, "size": size}


@app.post("/api/v1/questions", status_code=201)
def create_question(data: QuestionIn, current=Depends(user)):
    with connect() as db:
        cur = db.execute("INSERT INTO questions(author_id,title,body,category) VALUES(?,?,?,?)",
                         (current["id"], data.title, data.body, data.category))
        return question(db, cur.lastrowid)


@app.get("/api/v1/questions/{qid}")
def get_question(qid: int):
    with connect() as db:
        return question(db, qid)


@app.put("/api/v1/questions/{qid}")
def update_question(qid: int, data: QuestionIn, current=Depends(user)):
    with connect() as db:
        owned(question(db, qid), current)
        db.execute("UPDATE questions SET title=?,body=?,category=? WHERE id=?", (data.title, data.body, data.category, qid))
        return question(db, qid)


@app.delete("/api/v1/questions/{qid}", status_code=204)
def delete_question(qid: int, current=Depends(user)):
    with connect() as db:
        owned(question(db, qid), current)
        db.execute("DELETE FROM questions WHERE id=?", (qid,))


@app.get("/api/v1/questions/{qid}/answers")
def answers(qid: int):
    with connect() as db:
        question(db, qid)
        return [answer(db, x[0]) for x in db.execute("SELECT id FROM answers WHERE question_id=? ORDER BY id", (qid,))]


@app.post("/api/v1/questions/{qid}/answers", status_code=201)
def create_answer(qid: int, data: AnswerIn, current=Depends(user)):
    with connect() as db:
        question(db, qid)
        cur = db.execute(
            "INSERT INTO answers(question_id,author_id,body,source_name,source_url,applicable_scope,information_updated_at) VALUES(?,?,?,?,?,?,?)",
            (qid, current["id"], data.body, data.source_name, data.source_url,
             data.applicable_scope, data.information_updated_at),
        )
        return answer(db, cur.lastrowid)


@app.get("/api/v1/answers/{aid}/comments")
def answer_comments(aid: int):
    with connect() as db:
        answer(db, aid)
        return [dict(x) for x in db.execute(
            "SELECT c.id, c.body, c.created_at, u.username AS author FROM answer_comments c JOIN users u ON u.id=c.author_id WHERE c.answer_id=? ORDER BY c.id",
            (aid,),
        )]


@app.post("/api/v1/answers/{aid}/comments", status_code=201)
def create_answer_comment(aid: int, data: CommentIn, current=Depends(user)):
    with connect() as db:
        answer(db, aid)
        cur = db.execute(
            "INSERT INTO answer_comments(answer_id,author_id,body) VALUES(?,?,?)",
            (aid, current["id"], data.body),
        )
        return row(db, "SELECT c.id, c.body, c.created_at, u.username AS author FROM answer_comments c JOIN users u ON u.id=c.author_id WHERE c.id=?", (cur.lastrowid,))


@app.put("/api/v1/answers/{aid}")
def update_answer(aid: int, data: AnswerIn, current=Depends(user)):
    with connect() as db:
        owned(answer(db, aid), current)
        db.execute(
            "UPDATE answers SET body=?,source_name=?,source_url=?,applicable_scope=?,information_updated_at=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (data.body, data.source_name, data.source_url, data.applicable_scope,
             data.information_updated_at, aid),
        )
        return answer(db, aid)


@app.delete("/api/v1/answers/{aid}", status_code=204)
def delete_answer(aid: int, current=Depends(user)):
    with connect() as db:
        item = answer(db, aid)
        owned(item, current)
        db.execute("UPDATE questions SET accepted_answer_id=NULL,is_resolved=0 WHERE accepted_answer_id=?", (aid,))
        db.execute("DELETE FROM answers WHERE id=?", (aid,))


@app.post("/api/v1/questions/{qid}/accept/{aid}")
def accept(qid: int, aid: int, current=Depends(user)):
    with connect() as db:
        owned(question(db, qid), current)
        if answer(db, aid)["question_id"] != qid:
            raise HTTPException(400, "回答不属于该问题")
        db.execute("UPDATE questions SET accepted_answer_id=?,is_resolved=1 WHERE id=?", (aid, qid))
        return question(db, qid)


@app.post("/api/v1/questions/{qid}/resolve")
def resolve(qid: int, current=Depends(user)):
    with connect() as db:
        owned(question(db, qid), current)
        db.execute("UPDATE questions SET is_resolved=1 WHERE id=?", (qid,))
        return question(db, qid)


def toggle(table, key, target_id, current):
    with connect() as db:
        found = db.execute(f"SELECT 1 FROM {table} WHERE user_id=? AND {key}=?", (current["id"], target_id)).fetchone()
        if found:
            db.execute(f"DELETE FROM {table} WHERE user_id=? AND {key}=?", (current["id"], target_id))
        else:
            db.execute(f"INSERT INTO {table}(user_id,{key}) VALUES(?,?)", (current["id"], target_id))
        return not bool(found)


@app.post("/api/v1/questions/{qid}/favorite")
def favorite(qid: int, current=Depends(user)):
    with connect() as db:
        question(db, qid)
    return {"favorited": toggle("favorites", "question_id", qid, current)}


@app.get("/api/v1/me/favorites")
def favorites(current=Depends(user)):
    with connect() as db:
        ids = [x[0] for x in db.execute("SELECT question_id FROM favorites WHERE user_id=? ORDER BY question_id DESC", (current["id"],))]
        return [question(db, qid) for qid in ids]


@app.post("/api/v1/answers/{aid}/like")
def like(aid: int, current=Depends(user)):
    with connect() as db:
        answer(db, aid)
    return {"liked": toggle("likes", "answer_id", aid, current)}


@app.post("/api/v1/answers/{aid}/favorite")
def favorite_answer(aid: int, current=Depends(user)):
    with connect() as db:
        answer(db, aid)
    return {"favorited": toggle("answer_favorites", "answer_id", aid, current)}


@app.get("/api/v1/me/answer-favorites")
def answer_favorites(current=Depends(user)):
    with connect() as db:
        rows = db.execute("SELECT a.id, a.question_id, q.title FROM answer_favorites f JOIN answers a ON a.id=f.answer_id JOIN questions q ON q.id=a.question_id WHERE f.user_id=? ORDER BY a.id DESC", (current["id"],)).fetchall()
        return [{"answer_id": row[0], "question_id": row[1], "question_title": row[2], **answer(db, row[0])} for row in rows]
