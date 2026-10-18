"""初始化数据：管理员账号与演示数据。

* ``ensure_bootstrap_admin`` 由配置项驱动，启动时自动执行；
* ``seed_demo_data`` 用于前端联调，可通过 MUC_QA_SEED_DEMO_DATA=true 开启，
  也可以直接运行 scripts/seed_demo.py。
两者都具备幂等性，重复执行不会产生重复数据。
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from app.core.config import Settings
from app.core.security import hash_password
from app.db.database import BaseDatabase
from app.repositories import answers as answers_repo
from app.repositories import categories as categories_repo
from app.repositories import favorites as favorites_repo
from app.repositories import questions as questions_repo
from app.repositories import users as users_repo

DEMO_PASSWORD = "Demo12345"

DEMO_USERS = (
    {
        "username": "demo_xuezhang",
        "email": "xuezhang@example.com",
        "nickname": "学长阿泽",
        "bio": "计算机科学与技术 · 大三，熟悉选课与培养方案。",
    },
    {
        "username": "demo_xuemei",
        "email": "xuemei@example.com",
        "nickname": "学妹小鹿",
        "bio": "新闻传播学院 · 大二，喜欢整理校园办事攻略。",
    },
    {
        "username": "demo_teacher",
        "email": "teacher@example.com",
        "nickname": "辅导员助理",
        "bio": "负责学院日常事务解答。",
    },
)

DEMO_QUESTIONS = (
    {
        "author": "demo_xuemei",
        "category": "course-selection",
        "title": "专业选修课应该按兴趣选还是按给分选？",
        "content": (
            "下学期要选专业选修课了，学长学姐有的说按兴趣选更容易坚持，"
            "也有人说按给分选能保住绩点。大家都是怎么权衡的？"
        ),
        "tags": ["选课", "绩点", "专业选修"],
        "answers": (
            {
                "author": "demo_xuezhang",
                "content": (
                    "我的做法是：先确定自己后面想做的方向，再在方向内挑给分相对友好的课。"
                    "完全不感兴趣的课即使给分高，学期末也很难投入时间。"
                ),
                "accepted": True,
            },
            {
                "author": "demo_teacher",
                "content": "建议同时看一下培养方案里这门课的先修要求，避免影响后续必修课安排。",
                "accepted": False,
            },
        ),
    },
    {
        "author": "demo_xuemei",
        "category": "admin-process",
        "title": "在读证明和成绩单分别要去哪里办理？",
        "content": "实习单位需要在读证明和成绩单，不太清楚校内流程，需要带什么材料吗？",
        "tags": ["办事流程", "在读证明", "成绩单"],
        "answers": (
            {
                "author": "demo_teacher",
                "content": (
                    "在读证明一般在学院教务办公室开具；成绩单到教务处自助打印机或教务窗口办理。"
                    "记得带校园卡，如果单位要求盖章，提前问清是否需要密封件。"
                ),
                "accepted": True,
            },
        ),
    },
    {
        "author": "demo_xuezhang",
        "category": "course-study",
        "title": "数据结构的图部分怎么入门比较好？",
        "content": "课本上图的算法比较抽象，有没有更适合入门的顺序或者练习方式？",
        "tags": ["数据结构", "学习路线"],
        "answers": (
            {
                "author": "demo_xuemei",
                "content": "我是先把邻接表遍历手写一遍，再用题目练习，感觉比直接看代码更有效。",
                "accepted": False,
            },
        ),
    },
)


def ensure_bootstrap_admin(database: BaseDatabase, settings: Settings) -> Optional[str]:
    """按配置创建管理员账号，返回创建的用户名；未配置时返回 None。"""
    username = (settings.bootstrap_admin_username or "").strip()
    password = (settings.bootstrap_admin_password or "").strip()
    if not username or not password:
        return None

    email = (settings.bootstrap_admin_email or f"{username}@example.com").strip()
    with database.session() as session:
        if users_repo.get_by_username(session, username):
            return None
        try:
            users_repo.create(
                session,
                username=username,
                email=email,
                password_hash=hash_password(password),
                nickname="系统管理员",
                role="admin",
            )
        except ValueError as exc:
            print(f"[seed] 管理员账号创建失败：{exc}")
            return None
    return username


def seed_demo_data(database: BaseDatabase) -> Dict[str, Any]:
    """写入演示数据，返回统计信息；若已有问题数据则跳过。"""
    with database.session() as session:
        existing_questions = int(session.query_value("SELECT COUNT(*) FROM questions", default=0))
    if existing_questions > 0:
        return {"skipped": True, "reason": "questions 表已有数据"}

    user_ids: Dict[str, int] = {}
    with database.session() as session:
        for item in DEMO_USERS:
            existing = users_repo.get_by_username(session, item["username"])
            if existing:
                user_ids[item["username"]] = int(existing["id"])
                continue
            created = users_repo.create(
                session,
                username=item["username"],
                email=item["email"],
                password_hash=hash_password(DEMO_PASSWORD),
                nickname=item["nickname"],
                role="student",
            )
            users_repo.update_profile(session, int(created["id"]), {"bio": item["bio"]})
            user_ids[item["username"]] = int(created["id"])

        question_count = 0
        answer_count = 0
        for item in DEMO_QUESTIONS:
            category = categories_repo.get_by_slug(session, item["category"])
            question_id = questions_repo.create(
                session,
                author_id=user_ids[item["author"]],
                title=item["title"],
                content=item["content"],
                category_id=int(category["id"]) if category else None,
                tags=item["tags"],
            )
            question_count += 1
            for answer_item in item["answers"]:
                answer_id = answers_repo.create(
                    session,
                    question_id=question_id,
                    author_id=user_ids[answer_item["author"]],
                    content=answer_item["content"],
                )
                answer_count += 1
                if answer_item["accepted"]:
                    answers_repo.set_accepted(session, answer_id, True)
                    questions_repo.set_accepted_answer(session, question_id, answer_id)
                    questions_repo.set_solved(session, question_id, True)

        # 一些互动数据，方便前端看到非零计数
        first_question = session.query_one(
            "SELECT id FROM questions ORDER BY id ASC LIMIT 1"
        )
        if first_question:
            questions_repo.like(session, int(first_question["id"]), user_ids["demo_xuezhang"])
            questions_repo.like(session, int(first_question["id"]), user_ids["demo_teacher"])
            favorites_repo.add(session, user_ids["demo_xuezhang"], "question", int(first_question["id"]))
            questions_repo.increment_views(session, int(first_question["id"]), amount=12)

    return {
        "skipped": False,
        "users": len(user_ids),
        "questions": question_count,
        "answers": answer_count,
        "demo_password": DEMO_PASSWORD,
    }
