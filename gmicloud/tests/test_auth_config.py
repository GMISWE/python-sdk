import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

import jwt

from gmicloud._internal._client import _auth_config
from gmicloud._internal._client._iam_client import IAMClient


def _make_jwt(exp: int, user_id: str = "user-123") -> str:
    return jwt.encode(
        {"userId": user_id, "exp": exp},
        "test-hmac-secret-key-at-least-32-bytes",
        algorithm="HS256",
    )


class TestRefreshTokenLoginFallback(unittest.TestCase):
    def test_login_uses_valid_saved_refresh_token_without_relogin(self):
        future_exp = int(time.time()) + 3600
        saved_refresh = _make_jwt(future_exp)
        new_access = _make_jwt(future_exp, user_id="user-123")
        new_refresh = _make_jwt(future_exp + 3600)

        with TemporaryDirectory() as tmpdir:
            with patch.object(_auth_config.Path, "home", return_value=Path(tmpdir)):
                _auth_config.write_user_refresh_token_to_system_config("a@b.com", saved_refresh)

                client = IAMClient(client_id="cid", email="a@b.com", password="pw")
                client.client = MagicMock()
                client.client.patch.return_value = {
                    "accessToken": new_access,
                    "refreshToken": new_refresh,
                }
                client.client.get.return_value = {
                    "user": {"id": "user-123", "email": "a@b.com"},
                    "organization": {"id": "org-1", "name": "Org"},
                }

                self.assertTrue(client.login())
                client.client.patch.assert_called_once()
                client.client.post.assert_not_called()
                self.assertEqual(client.get_access_token(), new_access)

    def test_login_falls_back_to_password_login_when_refresh_fails(self):
        future_exp = int(time.time()) + 3600
        saved_refresh = _make_jwt(future_exp)
        new_access = _make_jwt(future_exp, user_id="user-123")
        new_refresh = _make_jwt(future_exp + 3600)

        with TemporaryDirectory() as tmpdir:
            with patch.object(_auth_config.Path, "home", return_value=Path(tmpdir)):
                _auth_config.write_user_refresh_token_to_system_config("a@b.com", saved_refresh)

                client = IAMClient(client_id="cid", email="a@b.com", password="pw")
                client.client = MagicMock()
                client.client.patch.side_effect = RuntimeError("revoked")
                client.client.post.side_effect = [
                    {"authToken": "auth-tok", "is2FARequired": False},
                    {"accessToken": new_access, "refreshToken": new_refresh},
                ]
                client.client.get.return_value = {
                    "user": {"id": "user-123", "email": "a@b.com"},
                    "organization": {"id": "org-1", "name": "Org"},
                }

                self.assertTrue(client.login())
                self.assertEqual(client.client.post.call_count, 2)
                self.assertEqual(client.get_access_token(), new_access)
                self.assertEqual(
                    _auth_config.get_user_refresh_token_from_system_config("a@b.com"),
                    new_refresh,
                )

    def test_corrupted_config_file_does_not_crash_read_or_write(self):
        with TemporaryDirectory() as tmpdir:
            cfg = Path(tmpdir) / _auth_config.CONFIG_FILE_NAME
            cfg.write_text("{not-json", encoding="utf-8")
            with patch.object(_auth_config.Path, "home", return_value=Path(tmpdir)):
                self.assertIsNone(_auth_config.get_user_refresh_token_from_system_config("a@b.com"))
                self.assertTrue(_auth_config.write_user_refresh_token_to_system_config("a@b.com", "tok"))
                self.assertEqual(_auth_config.get_user_refresh_token_from_system_config("a@b.com"), "tok")
