import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from camera_common import CameraConfigError
from camera_viewer_rtsp import rtsp_url
from generate_camera_viewer_env import ensure_private_recordings_dir, render_env, write_env


class CameraViewerTests(unittest.TestCase):
    def test_video_inputs_are_only_the_named_go2rtc_streams(self):
        with patch.dict(os.environ, {"TAPO_RTSP_SOURCE": "go2rtc"}):
            main = rtsp_url("192.168.10.2", 554, "camera", "secret", "stream1")
            sub = rtsp_url("192.168.10.2", 554, "camera", "secret", "stream2")
        self.assertEqual(main, "rtsp://go2rtc:8554/tapo_main")
        self.assertEqual(sub, "rtsp://go2rtc:8554/tapo_sub")
        self.assertNotIn("192.168.10.2", main + sub)
        self.assertNotIn("secret", main + sub)

    def test_video_source_fails_closed_without_go2rtc(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                rtsp_url("camera", 554, "user", "password", "stream1")
        with patch.dict(os.environ, {"TAPO_RTSP_SOURCE": "direct"}):
            with self.assertRaises(RuntimeError):
                rtsp_url("camera", 554, "user", "password", "stream1")

    def test_unknown_camera_stream_is_rejected(self):
        with patch.dict(os.environ, {"TAPO_RTSP_SOURCE": "go2rtc"}):
            with self.assertRaises(ValueError):
                rtsp_url("camera", 554, "user", "password", "other")

    def test_generated_compose_env_contains_only_camera_account(self):
        rendered = render_env({
            "TAPO_IP": "192.168.10.2",
            "TAPO_RTSP_USER": "camera-user",
            "TAPO_RTSP_PASSWORD": "safe $ password",
            "TAPO_STREAM": "stream2",
        })
        self.assertIn("TAPO_HOST='192.168.10.2'", rendered)
        self.assertIn("TAPO_USER='camera-user'", rendered)
        self.assertIn("TAPO_PASS='safe $ password'", rendered)
        self.assertIn("TAPO_STREAM='stream2'", rendered)
        self.assertNotIn("TAPO_CLOUD_PASS", rendered)
        self.assertNotIn("go2rtc", rendered)

    def test_camera_viewer_env_rejects_non_private_host_and_invalid_port(self):
        values = {
            "TAPO_IP": "8.8.8.8",
            "TAPO_RTSP_USER": "camera-user",
            "TAPO_RTSP_PASSWORD": "camera-password",
        }
        with self.assertRaises(CameraConfigError):
            render_env(values)
        values["TAPO_IP"] = "192.168.10.2"
        values["TAPO_ONVIF_PORT"] = "70000"
        with self.assertRaises(CameraConfigError):
            render_env(values)

    def test_secret_file_is_private_and_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory) / "camera-viewer.env"
            write_env(output, "TAPO_PASS='private'\n")
            self.assertEqual(output.read_text(), "TAPO_PASS='private'\n")
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                write_env(output, "TAPO_PASS='replacement'\n")
            self.assertEqual(output.read_text(), "TAPO_PASS='private'\n")

    def test_recordings_directory_is_created_with_private_permissions(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "nested" / "recordings"
            ensure_private_recordings_dir(path)
            self.assertTrue(path.is_dir())
            self.assertEqual(path.stat().st_mode & 0o777, 0o700)


if __name__ == "__main__":
    unittest.main()
