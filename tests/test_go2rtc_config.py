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
            for path in (
                root,
                root / "chronosnap",
                root / "chronosnap" / "captures",
                root / "chronosnap" / "timelapses",
                root / "chronosnap" / "state",
            ):
                self.assertTrue(path.is_dir())
                if os.name == "posix":
                    self.assertEqual(path.stat().st_mode & 0o777, 0o700)

    @unittest.skipIf(os.name != "posix", "POSIX directory modes are required")
    def test_existing_insecure_directory_is_preserved_and_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "hub"
            root.mkdir(mode=0o755)
            root.chmod(0o755)
            with self.assertRaises(PermissionError):
                initialize_dirs(root)
            self.assertEqual(root.stat().st_mode & 0o777, 0o755)

    @unittest.skipIf(os.name != "posix", "POSIX symlink behavior is required")
    def test_existing_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "hub"
            outside = Path(tmp) / "outside"
            outside.mkdir(mode=0o700)
            root.symlink_to(outside, target_is_directory=True)
            with self.assertRaises(OSError):
                initialize_dirs(root)
            self.assertFalse((outside / "chronosnap").exists())


if __name__ == "__main__":
    unittest.main()
