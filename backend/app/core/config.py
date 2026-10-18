"""应用配置。

读取优先级：真实环境变量 > backend/.env 文件 > 代码内默认值。
只使用标准库实现，不依赖 python-dotenv。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import List, Optional

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_ENV_FILE = BACKEND_DIR / ".env"

ENV_PREFIX = "MUC_QA_"
DEFAULT_SECRET_KEY = "dev-only-insecure-secret-change-me"
DEFAULT_APP_NAME = "MUC_QA 校园学习与生活问答交流平台 API"
DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173,http://127.0.0.1:5173,"
    "http://localhost:3000,http://127.0.0.1:3000,"
    "http://localhost:8080,http://127.0.0.1:8080,"
    "http://localhost:5500,http://127.0.0.1:5500"
)
DEFAULT_CORS_ORIGIN_REGEX = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"

# 这些环境下允许使用默认密钥，方便本地一键跑通
SAFE_ENVIRONMENTS = {"development", "dev", "test", "local"}


def _strip_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"\"", "'"}:
        return value[1:-1]
    return value


def load_env_file(path: Optional[Path] = None) -> None:
    """把 .env 中的键值对写入 os.environ，已存在的真实环境变量优先。"""
    env_path = Path(path) if path else DEFAULT_ENV_FILE
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        os.environ.setdefault(key, _strip_quotes(value.strip()))


def _env(name: str, default: Optional[str] = None) -> Optional[str]:
    value = os.environ.get(ENV_PREFIX + name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def _env_bool(name: str, default: bool) -> bool:
    raw = _env(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on", "y"}


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise RuntimeError(f"环境变量 {ENV_PREFIX}{name} 必须是整数，当前值：{raw!r}") from exc


def _env_list(name: str, default: str) -> List[str]:
    raw = _env(name, default) or ""
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    """全部运行期配置项。"""

    environment: str = "development"
    debug: bool = False
    app_name: str = DEFAULT_APP_NAME
    app_version: str = "1.0.0"
    api_prefix: str = "/api/v1"

    secret_key: str = DEFAULT_SECRET_KEY
    access_token_expire_minutes: int = 60 * 24 * 7

    database_url: str = "sqlite:///data/muc_qa.db"

    cors_origins: List[str] = field(default_factory=list)
    cors_origin_regex: Optional[str] = DEFAULT_CORS_ORIGIN_REGEX

    seed_demo_data: bool = False

    default_page_size: int = 20
    max_page_size: int = 100

    host: str = "127.0.0.1"
    port: int = 8000
    reload: bool = False

    bootstrap_admin_username: Optional[str] = None
    bootstrap_admin_email: Optional[str] = None
    bootstrap_admin_password: Optional[str] = None

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() not in SAFE_ENVIRONMENTS

    @property
    def access_token_expire_seconds(self) -> int:
        return self.access_token_expire_minutes * 60

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            environment=_env("ENV", "development") or "development",
            debug=_env_bool("DEBUG", False),
            app_name=_env("APP_NAME", DEFAULT_APP_NAME) or DEFAULT_APP_NAME,
            app_version=_env("APP_VERSION", "1.0.0") or "1.0.0",
            api_prefix=_env("API_PREFIX", "/api/v1") or "/api/v1",
            secret_key=_env("SECRET_KEY", DEFAULT_SECRET_KEY) or DEFAULT_SECRET_KEY,
            access_token_expire_minutes=_env_int("ACCESS_TOKEN_EXPIRE_MINUTES", 60 * 24 * 7),
            database_url=_env("DATABASE_URL", "sqlite:///data/muc_qa.db") or "sqlite:///data/muc_qa.db",
            cors_origins=_env_list("CORS_ORIGINS", DEFAULT_CORS_ORIGINS),
            cors_origin_regex=_env("CORS_ORIGIN_REGEX", DEFAULT_CORS_ORIGIN_REGEX),
            seed_demo_data=_env_bool("SEED_DEMO_DATA", False),
            default_page_size=_env_int("DEFAULT_PAGE_SIZE", 20),
            max_page_size=_env_int("MAX_PAGE_SIZE", 100),
            host=_env("HOST", "127.0.0.1") or "127.0.0.1",
            port=_env_int("PORT", 8000),
            reload=_env_bool("RELOAD", False),
            bootstrap_admin_username=_env("BOOTSTRAP_ADMIN_USERNAME"),
            bootstrap_admin_email=_env("BOOTSTRAP_ADMIN_EMAIL"),
            bootstrap_admin_password=_env("BOOTSTRAP_ADMIN_PASSWORD"),
        )

    def validate(self) -> None:
        """启动前做一次配置校验，尽早暴露错误配置。"""
        if self.is_production and self.secret_key == DEFAULT_SECRET_KEY:
            raise RuntimeError(
                "生产环境必须设置 MUC_QA_SECRET_KEY（当前仍是默认开发密钥）。"
                "可用 python -c \"import secrets;print(secrets.token_urlsafe(48))\" 生成。"
            )
        if self.access_token_expire_minutes <= 0:
            raise RuntimeError("MUC_QA_ACCESS_TOKEN_EXPIRE_MINUTES 必须大于 0")
        if self.max_page_size <= 0:
            raise RuntimeError("MUC_QA_MAX_PAGE_SIZE 必须大于 0")
        if not 1 <= self.default_page_size <= self.max_page_size:
            raise RuntimeError("MUC_QA_DEFAULT_PAGE_SIZE 必须介于 1 和 MUC_QA_MAX_PAGE_SIZE 之间")
        if not self.api_prefix.startswith("/"):
            raise RuntimeError("MUC_QA_API_PREFIX 必须以 / 开头")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """获取全局配置（带缓存）。"""
    load_env_file()
    settings = Settings.from_env()
    settings.validate()
    return settings


def reset_settings_cache() -> None:
    """清空配置缓存（测试或修改环境变量后调用）。"""
    get_settings.cache_clear()
