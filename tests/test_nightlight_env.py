import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

from camera_common import CameraConfigError
from generate_nightlight_env import render_config, write_config


class NightlightEnvTests(unittest.TestCase):
    def setUp(self):
        self.env = {
            "TAPO_IP": "192.168.1.101",
            "TAPO_RTSP_USER": "test user",
            "TAPO_RTSP_PASSWORD": "pw#word/@",
            "TAPO_STREAM": "stream1",
            "WEB_HOST": "192.168.1.72",
        }

    def test_low_resolution_stream_and_lan_host(self):
        with tempfile.TemporaryDirectory() as temp:
            value = render_config(self.env, Path(temp) / "state")
        self.assertIn(":554/stream2", value)
        self.assertIn("WEB_HOST=192.168.1.72", value)
        self.assertIn("RESP_ENABLED=1", value)
        self.assertNotIn("pw#word", value)
        self.assertIn("pw%23word%2F%40", value)

    def test_non_private_ip_rejected(self):
        self.env["TAPO_IP"] = "1.1.1.1"
        with self.assertRaises(CameraConfigError):
            render_config(self.env, Path("/tmp/state"))

    def test_web_host_must_be_approved_lan(self):
        self.env["WEB_HOST"] = "8.8.8.8"
        with self.assertRaises(CameraConfigError):
            render_config(self.env, Path("/tmp/state"))

    def test_web_host_is_required(self):
        del self.env["WEB_HOST"]
        with self.assertRaises(CameraConfigError):
            render_config(self.env, Path("/tmp/state"))

    def test_write_never_overwrites(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / ".env"
            write_config(dest, "SENTINEL=1\n")
            with self.assertRaises(FileExistsError):
                write_config(dest, "SENTINEL=2\n")
            self.assertEqual(dest.read_text(), "SENTINEL=1\n")
            if os.name != "nt":
                self.assertEqual(dest.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
