"""系统状态接口。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.api.deps import get_app_settings, get_database
from app.core.config import Settings
from app.core.utils import utc_now_iso
from app.db.database import BaseDatabase

router = APIRouter(tags=["系统"])


@router.get("/health", summary="健康检查", description="用于本地调试与部署探针，会验证数据库连通性。")
def health(
    database: Annotated[BaseDatabase, Depends(get_database)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> JSONResponse:
    backend, location = database.describe()
    database_ok = True
    error_message = None
    try:
        with database.session() as session:
            session.query_value("SELECT 1")
    except Exception as exc:  # pragma: no cover - 只在数据库异常时触发
        database_ok = False
        error_message = str(exc)

    payload = {
        "status": "ok" if database_ok else "degraded",
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "database": {"backend": backend, "location": location, "ok": database_ok},
        "time": utc_now_iso(),
    }
    if not database_ok:
        payload["error"] = error_message
        return JSONResponse(status_code=503, content=payload)
    return JSONResponse(status_code=200, content=payload)
