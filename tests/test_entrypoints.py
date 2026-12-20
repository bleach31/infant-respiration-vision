"""Smoke-test entrypoints without network access or camera credentials."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from breath_vis_controller import (
    COMPOSE_ENV,
    COMPOSE_FILE,
    NIGHTLIGHT_DIR,
    ChronoSnapService,
    NightlightProcessInfo,
    NightlightService,
    build_nightlight_process_env,
    compose_command,
    load_nightlight_settings,
    validate_config,
)


class EntrypointTests(unittest.TestCase):
    def setUp(self):
        self.ctx = tempfile.TemporaryDirectory()
        self.addCleanup(self.ctx.cleanup)
        self.tmp = Path(self.ctx.name)
        (self.tmp / ".env").write_text(
            "TAPO_IP=192.168.1.123\nTAPO_RTSP_USER=testuser\nTAPO_RTSP_PASSWORD=hello%4042\n",
            encoding="utf-8",
        )
        with (self.tmp / ".env").open("a", encoding="utf-8") as env_file:
            env_file.write("WEB_HOST=192.168.1.72\n")

    def run_script(self, filename, *args, env=None):
        return subprocess.run([sys.executable, str(SCRIPTS / filename), *args],
                              check=False, cwd=self.tmp, env=env, text=True, capture_output=True, timeout=10)

    def test_config_generation_never_overwrites(self):
        first = self.run_script("generate_breath_vis_config.py")
        self.assertEqual(first.returncode, 0, first.stderr)
        path = self.tmp / "data" / "breath-vis-config.yaml"
        content = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(content["server"]["host"], "192.168.1.72")
        self.assertIn("hello%254042", content["streams"]["c236"]["url"])
        second = self.run_script("generate_breath_vis_config.py")
        self.assertEqual(second.returncode, 2)

    def test_config_generation_can_select_main_and_sub_through_go2rtc(self):
        output = "data/breath-vis-go2rtc.yaml"
        result = self.run_script(
            "generate_breath_vis_config.py",
            "--go2rtc-streams",
            "--output",
            output,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ローカル専用", result.stdout)
        path = self.tmp / output
        config = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(set(config["streams"]), {"c236_main", "c236_sub"})
        self.assertEqual(
            config["streams"]["c236_main"]["url"],
            "rtsp://127.0.0.1:8554/tapo_main",
        )
        self.assertEqual(
            config["streams"]["c236_sub"]["url"],
            "rtsp://127.0.0.1:8554/tapo_sub",
        )
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertNotIn("testuser", path.read_text(encoding="utf-8"))
        self.assertNotIn("hello", path.read_text(encoding="utf-8"))

    def test_controller_accepts_only_private_dual_stream_config(self):
        config = {
            "server": {"host": "192.168.1.72", "port": 8092},
            "streams": {
                "c236_main": {"url": "rtsp://127.0.0.1:8554/tapo_main"},
                "c236_sub": {"url": "rtsp://127.0.0.1:8554/tapo_sub"},
            },
        }
        settings = validate_config(config, "192.168.1.72")
        self.assertEqual(settings.host, "192.168.1.72")
        self.assertEqual(settings.app_port, 8092)

        config["streams"]["c236_main"]["url"] = "rtsp://camera.example/stream1"
        with self.assertRaises(RuntimeError):
            validate_config(config, "192.168.1.72")

    def test_controller_rejects_mismatched_or_non_private_bind(self):
        config = {
            "server": {"host": "192.168.1.72", "port": 8092},
            "streams": {
                "c236_main": {"url": "rtsp://127.0.0.1:8554/tapo_main"},
                "c236_sub": {"url": "rtsp://127.0.0.1:8554/tapo_sub"},
            },
        }
        with self.assertRaises(RuntimeError):
            validate_config(config, "192.168.1.73")
        config["server"]["host"] = "0.0.0.0"
        with self.assertRaises(RuntimeError):
            validate_config(config, "0.0.0.0")

    def test_service_compose_commands_are_fixed_and_preserve_data(self):
        start = compose_command("start", "/usr/bin/docker")
        stop = compose_command("stop", "/usr/bin/docker")
        self.assertEqual(start[0], "/usr/bin/docker")
        self.assertEqual(stop[0], "/usr/bin/docker")
        self.assertIn(str(COMPOSE_FILE), start)
        self.assertIn(str(COMPOSE_ENV), start)
        self.assertEqual(start[-3:], ["up", "-d", "chronosnap"])
        self.assertEqual(stop[-2:], ["stop", "chronosnap"])
        self.assertNotIn("down", start + stop)
        self.assertNotIn("-v", start + stop)
        with self.assertRaises(ValueError):
            compose_command("arbitrary")

    def test_nightlight_environment_keeps_camera_config_and_uses_temporary_images(self):
        existing = {
            "RTSP_URL": "rtsp://user:password@camera.invalid/stream",
            "DEBUG_FILE": "/persistent/debug.jpg",
        }
        env = build_nightlight_process_env(
            existing,
            self.tmp / "debug.jpg",
            self.tmp / "capture_reference",
        )
        self.assertEqual(env["RTSP_URL"], existing["RTSP_URL"])
        self.assertEqual(env["DEBUG_FILE"], str(self.tmp / "debug.jpg"))
        self.assertEqual(env["CAPTURE_FLAG"], str(self.tmp / "capture_reference"))
        self.assertIn("vendor/nightlight/.env", env["NIGHTLIGHT_ENV_FILE"])

    def test_nightlight_settings_require_private_matching_ui_bind(self):
        env_file = self.tmp / "nightlight.env"
        env_file.write_text("WEB_HOST=192.168.1.72\nWEB_PORT=8848\n", encoding="utf-8")
        env_file.chmod(0o600)
        python = self.tmp / "venv-python"
        python.write_text("#!/bin/sh\n", encoding="utf-8")
        python.chmod(0o700)
        with patch("breath_vis_controller.NIGHTLIGHT_ENV", env_file), patch(
            "breath_vis_controller.NIGHTLIGHT_PYTHON", python
        ):
            settings = load_nightlight_settings("192.168.1.72")
            self.assertEqual((settings.host, settings.app_port), ("192.168.1.72", 8848))
            with self.assertRaises(RuntimeError):
                load_nightlight_settings("192.168.1.73")

    def test_chronosnap_status_distinguishes_container_from_http_health(self):
        service = ChronoSnapService("192.168.1.72")
        with patch.object(service, "_compose", return_value="running"), patch.object(
            service, "_health", return_value=False
        ):
            status = service.status()
        self.assertEqual(status["state"], "starting")
        self.assertFalse(status["can_start"])
        self.assertTrue(status["can_stop"])

        with patch.object(service, "_compose", return_value=""), patch.object(
            service, "_health", return_value=False
        ):
            status = service.status()
        self.assertEqual(status["state"], "stopped")
        self.assertTrue(status["can_start"])
        self.assertFalse(status["can_stop"])

    def test_nightlight_status_reports_partial_and_unverified_processes(self):
        service = NightlightService.__new__(NightlightService)
        service.settings = type("Settings", (), {"host": "192.168.1.72", "app_port": 8848})()
        service.lock = threading.RLock()
        tracker = NightlightProcessInfo(
            1, 1, 1, "nightlight.tracker", NIGHTLIGHT_DIR, False, False
        )
        processes = {"nightlight.tracker": [tracker], "nightlight.web": []}
        with patch.object(service, "_processes", return_value=processes), patch.object(
            service, "_health", return_value=False
        ), patch.object(service, "_groups_are_safe", return_value=True):
            status = service.status()
        self.assertEqual(status["state"], "partial")
        self.assertEqual(status["isolation"], "unverified")
        self.assertEqual(status["debug_frames"], "persistent-or-unverified")
        self.assertTrue(status["can_start"])
        self.assertTrue(status["can_stop"])

        with patch.object(service, "_processes", return_value=processes), patch.object(
            service, "_health", return_value=True
        ), patch.object(service, "_groups_are_safe", return_value=True):
            status = service.status()
        self.assertFalse(status["can_start"])

    def test_ffprobe_mock(self):
        if os.name == "nt":
            self.skipTest("fake executable is POSIX-only")
        fake = self.tmp / "ffprobe"
        fake.write_text("#!/bin/sh\nprintf '%s\\n' '{\"streams\":[{\"codec_type\":\"video\",\"codec_name\":\"h264\",\"width\":2880,\"height\":1620}]}'\n")
        fake.chmod(0o755)
        proc = self.run_script("probe_camera.py", env={**os.environ, "PATH": str(self.tmp) + os.pathsep + os.environ.get("PATH", "")})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["tracks"][0]["width"], 2880)
        self.assertNotIn("testuser", proc.stdout)
        self.assertNotIn("hello", proc.stdout)


if __name__ == "__main__":
    unittest.main()
