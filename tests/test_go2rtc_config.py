import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

from camera_common import CameraConfigError
from generate_go2rtc_config import initialize_dirs, render_config, write_config


class Go2rtcConfigTests(unittest.TestCase):
    def setUp(self):
        self.camera = {
            "TAPO_IP": "192.168.1.101",
            "TAPO_RTSP_USER": "test-user",
            "TAPO_RTSP_PASSWORD": "test-password/#@",
        }

    def test_streams_share_named_proxy(self):
        text = render_config(self.camera)
        self.assertIn("tapo_main:", text)
        self.assertIn("tapo_sub:", text)
        self.assertIn(":554/stream1", text)
        self.assertIn(":554/stream2", text)
        self.assertIn('listen: ":8554"', text)
        self.assertIn('listen: ""', text)
        self.assertNotIn("test-password/#@", text)
        self.assertIn("test-password%2F%23%40", text)

    def test_reject_public_address(self):
        self.camera["TAPO_IP"] = "8.8.8.8"
        with self.assertRaises(CameraConfigError):
            render_config(self.camera)

    def test_no_overwrite_and_file_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "hub"
            initialize_dirs(root)
            path = root / "go2rtc.yaml"
            write_config(path, "test")
            with self.assertRaises(FileExistsError):
                write_config(path, "bad")
            self.assertEqual(path.read_text(), "test")
            if os.name != "nt":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_directories_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "hub"
            initialize_dirs(root)
            for d in ("captures", "timelapses", "state"):
                self.assertTrue((root / "chronosnap" / d).is_dir())


if __name__ == "__main__":
    unittest.main()
