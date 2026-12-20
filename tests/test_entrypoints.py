"""Smoke-test entrypoints without network access or camera credentials."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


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
                              cwd=self.tmp, env=env, text=True, capture_output=True, timeout=10)

    def test_config_generation_never_overwrites(self):
        first = self.run_script("generate_breath_vis_config.py")
        self.assertEqual(first.returncode, 0, first.stderr)
        path = self.tmp / "data" / "breath-vis-config.yaml"
        content = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(content["server"]["host"], "192.168.1.72")
        self.assertIn("hello%254042", content["streams"]["c236"]["url"])
        second = self.run_script("generate_breath_vis_config.py")
        self.assertEqual(second.returncode, 2)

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
