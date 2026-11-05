"""密码哈希与强度校验。

使用 Python 标准库 hashlib.scrypt（内存硬函数，抗 GPU 暴力破解），
每个密码使用独立随机盐，存储格式自带参数，便于将来升级参数：

    scrypt$16384$8$1$<salt_base64>$<hash_base64>
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import secrets
import string

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128

SCRYPT_ALGORITHM = "scrypt"
SCRYPT_N = 1 << 14  # CPU/内存代价，必须为 2 的幂
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_SALT_BYTES = 16
SCRYPT_KEY_LENGTH = 32
# 需要 >= 128 * r * n（此处约 16MB），取 64MB 留出余量
SCRYPT_MAX_MEM = 64 * 1024 * 1024

WEAK_PASSWORDS = {
    "12345678",
    "123456789",
    "1234567890",
    "password",
    "password1",
    "passw0rd",
    "qwerty123",
    "abc12345",
    "admin123",
    "mucqa123",
    "11111111",
}


def _b64_encode(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _b64_decode(value: str) -> bytes:
    return base64.b64decode(value.encode("ascii"), validate=True)


def validate_password_strength(password: str) -> str:
    """校验密码强度，不通过则抛出 ValueError（由接口层转换为 422）。"""
    if not password or not password.strip():
        raise ValueError("密码不能为空")
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"密码长度至少为 {PASSWORD_MIN_LENGTH} 位")
    if len(password) > PASSWORD_MAX_LENGTH:
        raise ValueError(f"密码长度不能超过 {PASSWORD_MAX_LENGTH} 位")
    if not any(char.isalpha() for char in password):
        raise ValueError("密码必须包含字母")
    if not any(char.isdigit() for char in password):
        raise ValueError("密码必须包含数字")
    if password.lower() in WEAK_PASSWORDS:
        raise ValueError("密码过于简单，请更换更复杂的密码")
    return password


def generate_password(length: int = 12) -> str:
    """生成随机强密码（供脚本或初始化管理员账号使用）。"""
    if length < PASSWORD_MIN_LENGTH:
        length = PASSWORD_MIN_LENGTH
    alphabet = string.ascii_letters + string.digits
    while True:
        candidate = "".join(secrets.choice(alphabet) for _ in range(length))
        try:
            return validate_password_strength(candidate)
        except ValueError:
            continue


def hash_password(password: str) -> str:
    """使用 scrypt 生成密码哈希字符串。"""
    validate_password_strength(password)
    salt = secrets.token_bytes(SCRYPT_SALT_BYTES)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        maxmem=SCRYPT_MAX_MEM,
        dklen=SCRYPT_KEY_LENGTH,
    )
    return "$".join(
        [
            SCRYPT_ALGORITHM,
            str(SCRYPT_N),
            str(SCRYPT_R),
            str(SCRYPT_P),
            _b64_encode(salt),
            _b64_encode(derived),
        ]
    )


def verify_password(password: str, stored_hash: str) -> bool:
    """校验明文密码与数据库中的哈希是否匹配（恒定时间比较）。"""
    if not password or not stored_hash:
        return False
    try:
        algorithm, n_raw, r_raw, p_raw, salt_raw, hash_raw = stored_hash.split("$")
        if algorithm != SCRYPT_ALGORITHM:
            return False
        salt = _b64_decode(salt_raw)
        expected = _b64_decode(hash_raw)
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n_raw),
            r=int(r_raw),
            p=int(p_raw),
            maxmem=SCRYPT_MAX_MEM,
            dklen=len(expected),
        )
    except (ValueError, TypeError, binascii.Error):
        return False
    return hmac.compare_digest(derived, expected)
