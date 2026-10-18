"""搜索业务逻辑。"""

from __future__ import annotations

from app.core.errors import validation_failed
from app.core.pagination import Page
from app.db.database import Session
from app.schemas.answer import AnswerBrief
from app.schemas.question import QuestionBrief
from app.schemas.search import SearchResponse
from app.services import answer_service, question_service

VALID_SEARCH_TYPES = ("all", "question", "answer")


def search(
    session: Session,
    *,
    keyword: str,
    target_type: str = "all",
    page: int = 1,
    page_size: int = 20,
) -> SearchResponse:
    """关键词搜索：命中问题标题/正文与回答内容。"""
    text = (keyword or "").strip()
    if not text:
        raise validation_failed(
            "请输入搜索关键词", details=[{"field": "q", "message": "关键词不能为空"}]
        )

    scope = (target_type or "all").strip().lower()
    if scope not in VALID_SEARCH_TYPES:
        raise validation_failed(
            f"不支持的搜索范围：{target_type}",
            details=[{"field": "type", "message": f"可选值：{', '.join(VALID_SEARCH_TYPES)}"}],
        )

    empty_questions: Page[QuestionBrief] = Page.empty(page, page_size)
    empty_answers: Page[AnswerBrief] = Page.empty(page, page_size)

    questions_page = empty_questions
    answers_page = empty_answers

    if scope in ("all", "question"):
        questions_page = question_service.list_questions(
            session, keyword=text, page=page, page_size=page_size
        )

    if scope in ("all", "answer"):
        from app.repositories import answers as answers_repo

        rows, total = answers_repo.search(
            session, text, limit=page_size, offset=(page - 1) * page_size
        )
        answers_page = Page.build(
            [AnswerBrief.from_row(row) for row in rows], total, page, page_size
        )

    return SearchResponse(query=text, questions=questions_page, answers=answers_page)
