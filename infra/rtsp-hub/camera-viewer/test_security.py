"""Run inside the built viewer image with python3 - < test_security.py."""
import base64
import os
import unittest
from unittest.mock import patch

import serve_camera_viewer
import tapo_api


class ViewerSecurityTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "VIEWER_AUTH_MODE": "off",
            "VIEWER_AUTH_USER": "test-user",
            "VIEWER_AUTH_PASSWORD": "test-password",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = serve_camera_viewer.app.test_client()
        token = base64.b64encode(b"test-user:test-password").decode()
        self.headers = {"Authorization": "Basic " + token}

    def test_lan_viewer_without_login(self):
        self.assertEqual(self.client.get("/api/status").status_code, 200)
        self.assertEqual(self.client.get("/healthz").status_code, 200)

    def test_optional_basic_authentication(self):
        with patch.dict(os.environ, {"VIEWER_AUTH_MODE": "basic"}):
            self.assertEqual(self.client.get("/api/status").status_code, 401)
            self.assertEqual(self.client.get("/api/status", headers=self.headers).status_code, 200)

    def test_unknown_mode_fails_closed(self):
        with patch.dict(os.environ, {"VIEWER_AUTH_MODE": "unknown"}):
            self.assertEqual(self.client.get("/api/status").status_code, 503)

    def test_cross_site_read_is_rejected(self):
        self.assertEqual(self.client.get(
            "/api/status", headers={"Sec-Fetch-Site": "cross-site"}
        ).status_code, 403)

    def test_cross_site_and_session_rejected(self):
        headers = {"Origin": "http://untrusted.invalid"}
        self.assertEqual(self.client.post("/api/ptz/stop", headers=headers).status_code, 403)
        self.assertEqual(self.client.post("/api/session", json={}).status_code, 403)
        self.assertEqual(self.client.post("/api/light", data="on").status_code, 415)

    def test_failed_tapo_login_is_not_retried(self):
        light = tapo_api.TapoLight("unused", "test")
        with patch.object(tapo_api, "Tapo", side_effect=ValueError("invalid authentication")) as login:
            for _ in range(2):
                with self.assertRaises(tapo_api.TapoError):
                    light.state()
            self.assertEqual(login.call_count, 1)


if __name__ == "__main__":
    unittest.main()
