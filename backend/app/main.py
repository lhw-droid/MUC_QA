"""MUC_QA 后端应用入口。

启动方式：
    python run.py
    python -m uvicorn app.main:app --reload
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Dict, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.database import IntegrityError, open_database
from app.db.migrations import apply_migrations
from app.db.seeds import ensure_bootstrap_admin, seed_demo_data
from app.schemas.common import ERROR_RESPONSES, ErrorResponse

logger = logging.getLogger("muc_qa")

DESCRIPTION = """
中央民族大学校园学习与生活问答交流平台（MUC_QA）后端接口。

功能覆盖：注册登录、令牌鉴权、问题增删改查、分类 / 关键词 / 标签筛选、
回答管理、点赞收藏、已解决与采纳回答、分页与排序。

* 认证方式：`Authorization: Bearer <access_token>`
* 错误格式：`{"error": {"code": "...", "message": "...", "details": ...}}`
"""


def _register_exception_handlers(app: FastAPI) -> None:
    """把所有异常统一成 {"error": {...}} 结构，方便前端统一处理。"""

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_payload(), headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        details = []
        for error in exc.errors():
            location = [
                str(part) for part in error.get("loc", ()) if part not in ("body", "query", "path")
            ]
            details.append(
                {"field": ".".join(location) or "request", "message": error.get("msg", "参数不合法")}
            )
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "请求参数校验失败",
                    "details": details,
                }
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": "http_error",
                    "message": str(exc.detail),
                    "details": None,
                }
            },
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
        logger.warning("数据库约束冲突：%s", exc)
        return JSONResponse(
            status_code=409,
            content={
                "error": {
                    "code": "conflict",
                    "message": "数据冲突：存在重复记录或无效的关联数据",
                    "details": None,
                }
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("未处理的异常：%s", exc)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "internal_error",
                    "message": "服务器内部错误，请稍后重试",
                    "details": None,
                }
            },
        )


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    """创建 FastAPI 应用（测试可传入自定义配置）。"""
    config = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            database = open_database(config.database_url, echo=False)
        except RuntimeError as exc:
            logger.error("数据库初始化失败：%s", exc)
            raise
        app.state.database = database
        app.state.settings = config

        applied = apply_migrations(database)
        if applied:
            logger.info("已执行数据库迁移：%s", ", ".join(applied))

        created_admin = ensure_bootstrap_admin(database, config)
        if created_admin:
            logger.info("已创建管理员账号：%s", created_admin)

        if config.seed_demo_data:
            logger.info("演示数据写入结果：%s", seed_demo_data(database))

        backend, location = database.describe()
        logger.info("数据库已就绪：%s -> %s", backend, location)
        try:
            yield
        finally:
            database.close()
            logger.info("数据库连接已关闭")

    app = FastAPI(
        title=config.app_name,
        version=config.app_version,
        description=DESCRIPTION,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        responses={422: {"model": ErrorResponse, "description": "参数校验失败"}},
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_origin_regex=config.cors_origin_regex or None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["*"],
    )

    _register_exception_handlers(app)
    app.include_router(api_router, prefix=config.api_prefix)

    @app.get("/", tags=["系统"], summary="服务信息")
    def read_root() -> Dict[str, Any]:
        return {
            "name": config.app_name,
            "version": config.app_version,
            "environment": config.environment,
            "docs": "/docs",
            "openapi": "/openapi.json",
            "api_prefix": config.api_prefix,
        }

    return app


app = create_app()
