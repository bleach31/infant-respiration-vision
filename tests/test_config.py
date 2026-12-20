import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit, unquote

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

from camera_common import CameraConfigError, camera_rtsp_url, read_env, safe_error
from generate_breath_vis_config import make_config


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.env = {
            "TAPO_IP": "192.168.1.123",
            "TAPO_RTSP_USER": "baby viewer",
            "TAPO_RTSP_PASSWORD": "x@#:/s",
            "TAPO_STREAM": "stream1",
        }

    def test_encoded_url(self):
        url = camera_rtsp_url(self.env)
        parsed = urlsplit(url)
        self.assertEqual(parsed.hostname, self.env["TAPO_IP"])
        self.assertEqual(unquote(parsed.username), self.env["TAPO_RTSP_USER"])
        self.assertEqual(unquote(parsed.password), self.env["TAPO_RTSP_PASSWORD"])
        self.assertEqual(parsed.path, "/stream1")

    def test_public_ip_rejected(self):
        self.env["TAPO_IP"] = "8.8.8.8"
        with self.assertRaises(CameraConfigError):
            camera_rtsp_url(self.env)

    def test_no_credentials_rejected(self):
        self.env["TAPO_RTSP_PASSWORD"] = "CHANGE_ME"
        with self.assertRaises(CameraConfigError):
            camera_rtsp_url(self.env)

    def test_bad_stream_rejected(self):
        with self.assertRaises(CameraConfigError):
            camera_rtsp_url(self.env, "stream3")

    def test_no_shell_expansion(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / ".env"
            f.write_text("TAPO_IP=192.168.1.123\nTAPO_RTSP_PASSWORD='hello $USER'\n", encoding="utf-8")
            result = read_env(f)
            self.assertEqual(result["TAPO_RTSP_PASSWORD"], "hello $USER")

    def test_redaction(self):
        url = camera_rtsp_url(self.env)
        error = f"failed {url} user={self.env['TAPO_RTSP_USER']}"
        output = safe_error(error, url, self.env)
        self.assertNotIn(self.env["TAPO_RTSP_PASSWORD"], output)
        self.assertNotIn(self.env["TAPO_RTSP_USER"], output)
        self.assertNotIn(url, output)

    def test_breath_vis_schema(self):
        config = make_config(camera_rtsp_url(self.env), "192.168.1.72")
        self.assertEqual(config["server"]["host"], "192.168.1.72")
        self.assertEqual(config["streams"]["c236"]["roi"]["w"], .5)
        self.assertEqual(config["streams"]["c236"]["filter"]["display_mode"], "phase")

    def test_breath_vis_rejects_unapproved_host(self):
        with self.assertRaises(CameraConfigError):
            make_config(camera_rtsp_url(self.env), "8.8.8.8")


if __name__ == "__main__":
    unittest.main()
