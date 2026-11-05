"""访问令牌（JWT，HS256）。

为避免引入第三方依赖，这里用标准库实现了 RFC 7519 的 JWT 最小可用子集：
仅签发/校验 HS256，校验时会检查签名、exp、nbf、sub。
如果需要更换为 RS256 或使用 PyJWT，只需替换本文件的实现。
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, Mapping, Optional

from app.core.utils import utc_now

ALGORITHM = "HS256"
TOKEN_TYPE = "JWT"
RESERVED_CLAIMS = {"sub", "iat", "exp", "nbf", "jti", "iss", "aud"}


class TokenError(Exception):
    """令牌无效、签名不匹配或已过期。"""


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(value: str) -> bytes:
    if not isinstance(value, str) or not value:
        raise TokenError("令牌格式错误")
    padding = "=" * (-len(value) % 4)
    try:
        return base64.urlsafe_b64decode(value + padding)
    except (binascii.Error, ValueError) as exc:
        raise TokenError("令牌格式错误") from exc


def _json_bytes(payload: Mapping[str, Any]) -> bytes:
    # ensure_ascii=True：保证令牌只含 ASCII 字符，可直接放进 HTTP 头
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _json_loads(raw: bytes) -> Any:
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TokenError("令牌内容不是合法 JSON") from exc


def _sign(signing_input: bytes, secret: str) -> bytes:
    return hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()


def create_access_token(
    *,
    subject: Any,
    secret: str,
    expires_in_seconds: int,
    extra_claims: Optional[Mapping[str, Any]] = None,
    issued_at: Optional[datetime] = None,
) -> str:
    """签发访问令牌。"""
    if not secret:
        raise ValueError("签发令牌需要 secret")
    if expires_in_seconds <= 0:
        raise ValueError("expires_in_seconds 必须大于 0")

    issued = issued_at or utc_now()
    expires = issued + timedelta(seconds=expires_in_seconds)

    header = {"alg": ALGORITHM, "typ": TOKEN_TYPE}
    payload: Dict[str, Any] = {
        "sub": str(subject),
        "iat": int(issued.timestamp()),
        "exp": int(expires.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    if extra_claims:
        for key, value in extra_claims.items():
            if key not in RESERVED_CLAIMS:
                payload[key] = value

    segments = [_b64url_encode(_json_bytes(header)), _b64url_encode(_json_bytes(payload))]
    signing_input = ".".join(segments).encode("ascii")
    segments.append(_b64url_encode(_sign(signing_input, secret)))
    return ".".join(segments)


def decode_access_token(token: str, secret: str, *, leeway_seconds: int = 0) -> Dict[str, Any]:
    """校验并解析访问令牌，失败抛出 TokenError。"""
    if not token or not isinstance(token, str):
        raise TokenError("缺少令牌")
    parts = token.split(".")
    if len(parts) != 3:
        raise TokenError("令牌格式错误")
    header_raw, payload_raw, signature_raw = parts

    header = _json_loads(_b64url_decode(header_raw))
    if not isinstance(header, dict) or header.get("alg") != ALGORITHM:
        raise TokenError("不支持的签名算法")

    signing_input = f"{header_raw}.{payload_raw}".encode("ascii")
    expected = _sign(signing_input, secret)
    provided = _b64url_decode(signature_raw)
    if not hmac.compare_digest(expected, provided):
        raise TokenError("令牌签名校验失败")

    payload = _json_loads(_b64url_decode(payload_raw))
    if not isinstance(payload, dict):
        raise TokenError("令牌载荷格式错误")

    now = int(utc_now().timestamp())
    exp = payload.get("exp")
    if not isinstance(exp, (int, float)):
        raise TokenError("令牌缺少过期时间")
    if now > int(exp) + leeway_seconds:
        raise TokenError("令牌已过期")

    nbf = payload.get("nbf")
    if isinstance(nbf, (int, float)) and now + leeway_seconds < int(nbf):
        raise TokenError("令牌尚未生效")

    if not payload.get("sub"):
        raise TokenError("令牌缺少用户标识")

    return payload
