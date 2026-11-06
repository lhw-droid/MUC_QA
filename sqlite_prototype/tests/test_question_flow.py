"""验证匿名浏览、问答、来源字段和作者权限的完整流程。"""
import os
import sqlite3
from contextlib import closing
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))


def test_question_answer_flow():
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
        os.environ["MUC_QA_SQLITE_PATH"] = str(Path(folder) / "test.db")
        os.environ["MUC_QA_SECRET_KEY"] = "test-secret-only-with-at-least-32-bytes"
        sys.modules.pop("main", None)
        from main import app
        client = TestClient(app)
        assert client.get("/api/v1/health").json()["status"] == "ok"
        for username in ("alice", "bob"):
            response = client.post(
                "/api/v1/auth/register",
                json={"username": username, "email": f"{username}@example.test", "password": "strong-pass-123"},
            )
            assert response.status_code == 201
        def headers(username):
            response = client.post(
                "/api/v1/auth/login",
                json={"username": username, "password": "strong-pass-123"},
            )
            assert response.status_code == 200
            return {"Authorization": f"Bearer {response.json()['access_token']}"}

        alice, bob = headers("alice"), headers("bob")
        question = client.post(
            "/api/v1/questions",
            headers=alice,
            json={"title": "学分如何核对？", "body": "想确认本学期学分。", "category": "学分与毕业"},
        )
        assert question.status_code == 201
        qid = question.json()["id"]
        assert client.get("/api/v1/questions", params={"q": "学分", "category": "学分与毕业"}).json()["total"] == 1
        assert client.post(f"/api/v1/questions/{qid}/answers", json={"body": "未登录回答"}).status_code == 401
        assert client.put(
            f"/api/v1/questions/{qid}", headers=bob,
            json={"title": "改标题", "body": "内容", "category": "学习"},
        ).status_code == 403

        answer = client.post(
            f"/api/v1/questions/{qid}/answers",
            headers=bob,
            json={
                "body": "先查看培养方案，再咨询学院。",
                "source_name": "教务处通知",
                "source_url": "https://example.edu/notice",
                "applicable_scope": "2026级本科生",
                "information_updated_at": "2026-10-18",
            },
        )
        assert answer.status_code == 201
        aid = answer.json()["id"]
        assert answer.json()["source_name"] == "教务处通知"
        assert client.post(f"/api/v1/questions/{qid}/accept/{aid}", headers=bob).status_code == 403
        assert client.post(f"/api/v1/questions/{qid}/accept/{aid}", headers=alice).status_code == 200
        detail = client.get(f"/api/v1/questions/{qid}").json()
        assert detail["is_resolved"] == 1 and detail["accepted_answer_id"] == aid
        saved = client.get(f"/api/v1/questions/{qid}/answers").json()[0]
        assert saved["source_url"] == "https://example.edu/notice"


def test_existing_answer_is_preserved_during_source_migration():
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
        db_path = Path(folder) / "old.db"
        with closing(sqlite3.connect(db_path)) as db:
            db.executescript("""
                CREATE TABLE users(id INTEGER PRIMARY KEY, username TEXT, email TEXT, password_hash TEXT);
                CREATE TABLE questions(
                    id INTEGER PRIMARY KEY, author_id INTEGER, title TEXT, body TEXT,
                    category TEXT, is_resolved INTEGER, accepted_answer_id INTEGER, created_at TEXT);
                CREATE TABLE answers(
                    id INTEGER PRIMARY KEY, question_id INTEGER, author_id INTEGER,
                    body TEXT, created_at TEXT);
                INSERT INTO users VALUES(1,'old_user','old@example.test','unused');
                INSERT INTO questions VALUES(1,1,'旧问题','旧正文','学习',0,NULL,'2026-10-01');
                INSERT INTO answers VALUES(1,1,1,'原有回答','2026-10-02');
            """)
        os.environ["MUC_QA_SQLITE_PATH"] = str(db_path)
        sys.modules.pop("main", None)
        from main import app

        response = TestClient(app).get("/api/v1/questions/1/answers")
        assert response.status_code == 200
        answer = response.json()[0]
        assert answer["body"] == "原有回答"
        assert answer["updated_at"] == "2026-10-02"
        assert answer["source_name"] is None
