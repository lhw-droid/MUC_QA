"""注册、登录、令牌与个人资料测试。"""

from __future__ import annotations

import base64
import json

from tests.fixture import DEFAULT_PASSWORD, ApiTestCase


class RegisterTests(ApiTestCase):
    def test_register_success_returns_token_and_user(self) -> None:
        username = self.unique("reg")
        response = self.register_raw(username=username, email=f"{username}@example.com")
        self.assert_status(response, 201, "注册")
        self.assertTrue(response.body["access_token"])
        self.assertEqual(response.body["token_type"], "Bearer")
        self.assertGreater(response.body["expires_in"], 0)
        self.assertEqual(response.body["user"]["username"], username)
        self.assertEqual(response.body["user"]["role"], "student")

    def test_register_never_returns_password_hash(self) -> None:
        username = self.unique("hash")
        response = self.register_raw(username=username, email=f"{username}@example.com")
        self.assert_status(response, 201, "注册")
        self.assertNotIn("password", json.dumps(response.body).lower())
        self.assertNotIn("password_hash", response.body["user"])

    def test_register_duplicate_username_conflicts(self) -> None:
        username = self.unique("dup")
        first = self.register_raw(username=username, email=f"{username}@example.com")
        self.assert_status(first, 201, "首次注册")
        second = self.register_raw(username=username, email=f"{self.unique('other')}@example.com")
        self.assert_status(second, 409, "重复用户名")
        self.assert_error_code(second, "conflict")

    def test_register_duplicate_username_is_case_insensitive(self) -> None:
        username = self.unique("case")
        self.assert_status(
            self.register_raw(username=username, email=f"{username}@example.com"), 201, "首次注册"
        )
        response = self.register_raw(
            username=username.upper(), email=f"{self.unique('other')}@example.com"
        )
        self.assert_status(response, 409, "大小写不同的同名用户")

    def test_register_duplicate_email_conflicts(self) -> None:
        username = self.unique("mail")
        email = f"{username}@example.com"
        self.assert_status(self.register_raw(username=username, email=email), 201, "首次注册")
        response = self.register_raw(username=self.unique("other"), email=email)
        self.assert_status(response, 409, "重复邮箱")

    def test_register_rejects_invalid_email(self) -> None:
        username = self.unique("badmail")
        response = self.register_raw(username=username, email="not-an-email")
        self.assert_status(response, 422, "非法邮箱")
        self.assert_error_code(response, "validation_error")

    def test_register_rejects_invalid_username(self) -> None:
        for username in ("ab", "with space", "中文用户名", "a" * 21, "has-dash"):
            with self.subTest(username=username):
                response = self.register_raw(
                    username=username, email=f"{self.unique('u')}@example.com"
                )
                self.assert_status(response, 422, f"非法用户名 {username}")

    def test_register_rejects_weak_passwords(self) -> None:
        cases = {
            "过短": "Ab1",
            "纯字母": "abcdefgh",
            "纯数字": "123456789",
            "常见弱口令": "password1",
        }
        for label, password in cases.items():
            with self.subTest(case=label):
                username = self.unique("weak")
                response = self.register_raw(
                    username=username, email=f"{username}@example.com", password=password
                )
                self.assert_status(response, 422, f"弱密码（{label}）")

    def test_registered_user_can_login_immediately(self) -> None:
        user = self.make_user("login1")
        response = self.client.post(
            "/auth/login", body={"identifier": user["username"], "password": DEFAULT_PASSWORD}
        )
        self.assert_status(response, 200, "注册后立即登录")
        self.assertTrue(response.body["access_token"])


class LoginTests(ApiTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.user = cls.make_user("loginuser")

    def test_login_with_username(self) -> None:
        response = self.client.post(
            "/auth/login", body={"username": self.user["username"], "password": DEFAULT_PASSWORD}
        )
        self.assert_status(response, 200, "用户名登录")
        self.assertEqual(response.body["user"]["id"], self.user["id"])

    def test_login_with_email(self) -> None:
        response = self.client.post(
            "/auth/login", body={"email": self.user["email"], "password": DEFAULT_PASSWORD}
        )
        self.assert_status(response, 200, "邮箱登录")

    def test_login_with_identifier_keyword(self) -> None:
        response = self.client.post(
            "/auth/login", body={"identifier": self.user["username"], "password": DEFAULT_PASSWORD}
        )
        self.assert_status(response, 200, "identifier 登录")

    def test_login_is_case_insensitive_for_username(self) -> None:
        response = self.client.post(
            "/auth/login",
            body={"identifier": self.user["username"].upper(), "password": DEFAULT_PASSWORD},
        )
        self.assert_status(response, 200, "大小写不敏感登录")

    def test_login_without_identifier_is_rejected(self) -> None:
        response = self.client.post("/auth/login", body={"password": DEFAULT_PASSWORD})
        self.assert_status(response, 422, "缺少登录标识")

    def test_wrong_password_and_unknown_user_return_same_message(self) -> None:
        wrong_password = self.client.post(
            "/auth/login", body={"identifier": self.user["username"], "password": "WrongPass123"}
        )
        unknown_user = self.client.post(
            "/auth/login", body={"identifier": self.unique("ghost"), "password": DEFAULT_PASSWORD}
        )
        self.assert_status(wrong_password, 401, "密码错误")
        self.assert_status(unknown_user, 401, "用户不存在")
        self.assert_error_code(wrong_password, "unauthorized")
        self.assertEqual(
            wrong_password.body["error"]["message"],
            unknown_user.body["error"]["message"],
            "两种失败情况的提示必须一致，避免枚举账号",
        )


class TokenAndProfileTests(ApiTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.user = cls.make_user("profile")

    def test_me_requires_token(self) -> None:
        response = self.client.get("/auth/me")
        self.assert_status(response, 401, "未登录访问 /auth/me")
        self.assert_error_code(response, "unauthorized")
        self.assertEqual(response.header("www-authenticate"), "Bearer")

    def test_me_rejects_tampered_signature(self) -> None:
        token = self.user["token"]
        flipped = token[:-2] + ("aa" if not token.endswith("aa") else "bb")
        response = self.client.get("/auth/me", token=flipped)
        self.assert_status(response, 401, "签名被篡改的令牌")

    def test_me_rejects_tampered_payload(self) -> None:
        header, _, signature = self.user["token"].split(".")
        forged_payload = base64.urlsafe_b64encode(
            json.dumps({"sub": "1", "exp": 9999999999}).encode("utf-8")
        ).decode("ascii").rstrip("=")
        response = self.client.get("/auth/me", token=f"{header}.{forged_payload}.{signature}")
        self.assert_status(response, 401, "载荷被篡改的令牌")

    def test_me_rejects_garbage_token(self) -> None:
        for token in ("not-a-token", "a.b.c", "...."):
            with self.subTest(token=token):
                response = self.client.get("/auth/me", token=token)
                self.assert_status(response, 401, f"非法令牌 {token}")

    def test_me_returns_profile_with_stats(self) -> None:
        response = self.client.get("/auth/me", token=self.user["token"])
        self.assert_status(response, 200, "获取当前用户")
        self.assertEqual(response.body["username"], self.user["username"])
        self.assertEqual(response.body["email"], self.user["email"])
        for field in ("questions_count", "answers_count", "favorites_count"):
            self.assertIn(field, response.body)

    def test_update_profile(self) -> None:
        nickname = self.unique("昵称")
        response = self.client.patch(
            "/auth/me",
            body={"nickname": nickname, "bio": "自动化测试写入的简介"},
            token=self.user["token"],
        )
        self.assert_status(response, 200, "更新资料")
        self.assertEqual(response.body["nickname"], nickname)
        self.assertEqual(response.body["bio"], "自动化测试写入的简介")

    def test_update_profile_ignores_email_and_username(self) -> None:
        response = self.client.patch(
            "/auth/me",
            body={"nickname": self.unique("名字"), "email": "hacker@example.com", "username": "hacker"},
            token=self.user["token"],
        )
        self.assert_status(response, 200, "更新资料（尝试改邮箱/用户名）")
        self.assertEqual(response.body["email"], self.user["email"])
        self.assertEqual(response.body["username"], self.user["username"])

    def test_update_profile_rejects_invalid_avatar(self) -> None:
        response = self.client.patch(
            "/auth/me", body={"avatar_url": "javascript:alert(1)"}, token=self.user["token"]
        )
        self.assert_status(response, 422, "非法头像地址")

    def test_change_password_flow(self) -> None:
        user = self.make_user("passwd")
        new_password = "NewPass45678"

        wrong = self.client.put(
            "/auth/password",
            body={"old_password": "WrongOld123", "new_password": new_password},
            token=user["token"],
        )
        self.assert_status(wrong, 400, "当前密码错误")
        self.assert_error_code(wrong, "invalid_password")

        same = self.client.put(
            "/auth/password",
            body={"old_password": DEFAULT_PASSWORD, "new_password": DEFAULT_PASSWORD},
            token=user["token"],
        )
        self.assert_status(same, 422, "新旧密码相同")

        ok = self.client.put(
            "/auth/password",
            body={"old_password": DEFAULT_PASSWORD, "new_password": new_password},
            token=user["token"],
        )
        self.assert_status(ok, 200, "修改密码")

        old_login = self.client.post(
            "/auth/login", body={"identifier": user["username"], "password": DEFAULT_PASSWORD}
        )
        self.assert_status(old_login, 401, "旧密码应失效")

        new_login = self.client.post(
            "/auth/login", body={"identifier": user["username"], "password": new_password}
        )
        self.assert_status(new_login, 200, "新密码登录")
