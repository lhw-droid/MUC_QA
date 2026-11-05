"""密码哈希与访问令牌的单元测试（同步，无数据库）。"""

from __future__ import annotations

import base64
import json
import unittest
from datetime import timedelta

from app.core.security import (
    PASSWORD_MAX_LENGTH,
    PASSWORD_MIN_LENGTH,
    generate_password,
    hash_password,
    validate_password_strength,
    verify_password,
)
from app.core.tokens import ALGORITHM, TokenError, create_access_token, decode_access_token
from app.core.utils import normalize_tags, utc_now

SECRET = "unit-test-secret-key"


def b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def b64url_json(payload: dict) -> str:
    return b64url(json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("utf-8"))


class PasswordHashingTests(unittest.TestCase):
    def test_hash_is_salted_and_verifiable(self) -> None:
        password = "Test12345"
        first = hash_password(password)
        second = hash_password(password)
        self.assertNotEqual(first, second, "相同密码每次都应生成不同的盐")
        self.assertTrue(first.startswith("scrypt$"))
        self.assertEqual(len(first.split("$")), 6)
        self.assertTrue(verify_password(password, first))
        self.assertTrue(verify_password(password, second))

    def test_verify_rejects_wrong_password(self) -> None:
        stored = hash_password("Test12345")
        self.assertFalse(verify_password("Test12346", stored))
        self.assertFalse(verify_password("", stored))
        self.assertFalse(verify_password("Test12345", ""))

    def test_verify_never_raises_on_corrupted_hash(self) -> None:
        for corrupted in (
            "not-a-hash",
            "scrypt$16384$8$1$@@@$@@@",
            "bcrypt$16384$8$1$AAAA$BBBB",
            "scrypt$abc$8$1$AAAA$BBBB",
            "$".join(["scrypt", "16384", "8", "1"]),
        ):
            with self.subTest(corrupted=corrupted):
                self.assertFalse(verify_password("Test12345", corrupted))

    def test_unicode_password_supported(self) -> None:
        password = "密码Abc12345"
        self.assertTrue(verify_password(password, hash_password(password)))

    def test_password_strength_rules(self) -> None:
        for bad in ("", "   ", "Ab1", "abcdefgh", "12345678", "password1"):
            with self.subTest(password=bad):
                with self.assertRaises(ValueError):
                    validate_password_strength(bad)

    def test_password_length_limits(self) -> None:
        boundary = "a" * (PASSWORD_MIN_LENGTH - 1) + "b1"
        self.assertEqual(validate_password_strength(boundary), boundary)
        with self.assertRaises(ValueError):
            validate_password_strength("a1" * (PASSWORD_MAX_LENGTH // 2 + 2))

    def test_hash_password_rejects_weak_password(self) -> None:
        with self.assertRaises(ValueError):
            hash_password("12345678")

    def test_generated_password_always_valid(self) -> None:
        for _ in range(5):
            generated = generate_password(14)
            self.assertEqual(validate_password_strength(generated), generated)


class AccessTokenTests(unittest.TestCase):
    def test_round_trip(self) -> None:
        token = create_access_token(
            subject=42,
            secret=SECRET,
            expires_in_seconds=300,
            extra_claims={"username": "alice", "role": "student"},
        )
        self.assertEqual(token.count("."), 2)
        token.encode("ascii")  # 必须能直接放进 HTTP 头
        payload = decode_access_token(token, SECRET)
        self.assertEqual(payload["sub"], "42")
        self.assertEqual(payload["username"], "alice")
        self.assertEqual(payload["role"], "student")
        self.assertIn("exp", payload)
        self.assertIn("jti", payload)

    def test_header_uses_hs256(self) -> None:
        token = create_access_token(subject=1, secret=SECRET, expires_in_seconds=60)
        header = json.loads(base64.urlsafe_b64decode(token.split(".")[0] + "=="))
        self.assertEqual(header["alg"], ALGORITHM)

    def test_tampered_signature_rejected(self) -> None:
        token = create_access_token(subject=1, secret=SECRET, expires_in_seconds=60)
        head, payload, signature = token.split(".")
        flipped = ("B" if signature.startswith("A") else "A") + signature[1:]
        with self.assertRaises(TokenError):
            decode_access_token(f"{head}.{payload}.{flipped}", SECRET)

    def test_tampered_payload_rejected(self) -> None:
        token = create_access_token(subject=1, secret=SECRET, expires_in_seconds=60)
        head, _, signature = token.split(".")
        forged = b64url_json({"sub": "999", "exp": 9999999999})
        with self.assertRaises(TokenError):
            decode_access_token(f"{head}.{forged}.{signature}", SECRET)

    def test_alg_none_attack_rejected(self) -> None:
        forged_header = b64url_json({"alg": "none", "typ": "JWT"})
        forged_payload = b64url_json({"sub": "999", "exp": 9999999999})
        with self.assertRaises(TokenError):
            decode_access_token(f"{forged_header}.{forged_payload}.", SECRET)

    def test_wrong_secret_rejected(self) -> None:
        token = create_access_token(subject=1, secret=SECRET, expires_in_seconds=60)
        with self.assertRaises(TokenError):
            decode_access_token(token, "another-secret")

    def test_expired_token_rejected(self) -> None:
        token = create_access_token(
            subject=1,
            secret=SECRET,
            expires_in_seconds=60,
            issued_at=utc_now() - timedelta(hours=2),
        )
        with self.assertRaises(TokenError):
            decode_access_token(token, SECRET)

    def test_malformed_tokens_rejected(self) -> None:
        for token in ("", "abc", "a.b", "a.b.c.d", "....", "!!.??.=="):
            with self.subTest(token=token):
                with self.assertRaises(TokenError):
                    decode_access_token(token, SECRET)

    def test_extra_claims_cannot_override_reserved(self) -> None:
        token = create_access_token(
            subject=7, secret=SECRET, expires_in_seconds=60, extra_claims={"sub": "999", "exp": 1}
        )
        payload = decode_access_token(token, SECRET)
        self.assertEqual(payload["sub"], "7")
        self.assertNotEqual(payload["exp"], 1)

    def test_short_and_zero_expiry_rejected(self) -> None:
        with self.assertRaises(ValueError):
            create_access_token(subject=1, secret=SECRET, expires_in_seconds=0)
        with self.assertRaises(ValueError):
            create_access_token(subject=1, secret="", expires_in_seconds=60)


class TagNormalizationTests(unittest.TestCase):
    def test_normalizes_and_dedupes(self) -> None:
        self.assertEqual(normalize_tags(["  选课 ", "#绩点", "绩点", ""]), ["选课", "绩点"])

    def test_rejects_too_many_tags(self) -> None:
        with self.assertRaises(ValueError):
            normalize_tags([f"标签{i}" for i in range(6)])

    def test_rejects_too_long_tag(self) -> None:
        with self.assertRaises(ValueError):
            normalize_tags(["x" * 21])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
