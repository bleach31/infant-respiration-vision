import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


class ViewerBuildTests(unittest.TestCase):
    def test_login_free_compose_does_not_require_credential_file(self):
        compose = (ROOT / "infra/rtsp-hub/compose.yaml").read_text()
        self.assertIn('VIEWER_AUTH_MODE: "${VIEWER_AUTH_MODE:-off}"', compose)
        self.assertNotIn("camera-viewer-access.env", compose)

    def test_patch_applies_to_pinned_upstream(self):
        upstream = ROOT / "third_party/TapoWeb"
        if not (upstream / "app.py").exists():
            self.skipTest("TapoWeb submodule not initialized")
        patch = ROOT / "infra/rtsp-hub/camera-viewer/tapoweb.patch"
        subprocess.run(["git", "apply", "--check", str(patch)], cwd=upstream, check=True,
                       capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
