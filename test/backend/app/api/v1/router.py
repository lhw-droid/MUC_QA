"""汇总 v1 版本的所有路由。"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import answers, auth, categories, health, me, questions, search, users

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(me.router)
api_router.include_router(users.router)
api_router.include_router(categories.router)
api_router.include_router(questions.router)
api_router.include_router(answers.router)
api_router.include_router(search.router)
