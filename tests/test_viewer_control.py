from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from breath_vis_controller import ComposeWebService, compose_command


class ViewerControlTests(unittest.TestCase):
    def test_commands_only_target_viewer(self):
        for action, command in (("status", "ps"), ("start", "up"), ("stop", "stop")):
            args = compose_command(action, service="camera-viewer")
            self.assertEqual(args[-1], "camera-viewer")
            self.assertIn(command, args)
            self.assertNotIn("go2rtc", args)
            self.assertNotIn("down", args)
        start = compose_command("start", service="camera-viewer")
        self.assertIn("--no-deps", start)
        self.assertIn("--no-build", start)
        self.assertIn("never", start)

    def test_unknown_service_and_action_rejected(self):
        with self.assertRaises(ValueError):
            compose_command("start", service="go2rtc")
        with self.assertRaises(ValueError):
            compose_command("down", service="camera-viewer")

    def test_running_and_stopped_state(self):
        service = ComposeWebService("localhost", "camera-viewer", 18089, "/healthz", "Camera Viewer")
        with patch.object(service, "_compose", return_value="running"), patch.object(service, "_health", return_value=True):
            self.assertEqual(service.status(), {
                "state": "running", "health": "ok", "can_start": False, "can_stop": True,
            })
        with patch.object(service, "_compose", return_value="exited"), patch.object(service, "_health", return_value=False):
            self.assertEqual(service.status(), {
                "state": "stopped", "health": "unavailable", "can_start": True, "can_stop": False,
            })


if __name__ == "__main__":
    unittest.main()
