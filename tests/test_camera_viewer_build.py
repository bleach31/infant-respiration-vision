import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from generate_viewer_access import create_access


class ViewerBuildTests(unittest.TestCase):
    def test_access_file_is_private_and_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "access.env"
            create_access(path)
            original = path.read_bytes()
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                create_access(path)
            self.assertEqual(path.read_bytes(), original)

    def test_patch_applies_to_pinned_upstream(self):
        upstream = ROOT / "third_party/TapoWeb"
        if not (upstream / "app.py").exists():
            self.skipTest("TapoWeb submodule not initialized")
        patch = ROOT / "infra/rtsp-hub/camera-viewer/tapoweb.patch"
        subprocess.run(["git", "apply", "--check", str(patch)], cwd=upstream, check=True,
                       capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
