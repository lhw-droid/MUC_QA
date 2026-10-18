"""搜索响应模型。"""

from __future__ import annotations

from pydantic import BaseModel

from app.core.pagination import Page
from app.schemas.answer import AnswerBrief
from app.schemas.question import QuestionBrief


class SearchResponse(BaseModel):
    """关键词搜索：同时返回问题与回答的命中结果。"""

    query: str
    questions: Page[QuestionBrief]
    answers: Page[AnswerBrief]
