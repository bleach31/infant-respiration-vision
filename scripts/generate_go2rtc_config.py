"""Create an ignored go2rtc RTSP hub config from the existing local Tapo .env.

Only stdlib. Never overwrite or display camera passwords. Safe for Linux PoC.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import stat
import sys

from camera_common import CameraConfigError, camera_rtsp_url, read_env


def render_config(env: dict[str, str]) -> str:
    """JSON string scalars are also valid YAML: never concatenate raw secrets."""
    return "\n".join([
        "# GENERATED LOCALLY. Contains RTSP credentials; do not commit or share.",
        "# API and WebRTC listeners disabled for a local RTSP-only prototype.",
        'api:',
        '  listen: ""',
        'webrtc:',
        '  listen: ""',
        'rtsp:',
        '  listen: ":8554"',
        'streams:',
        '  tapo_main: ' + json.dumps(camera_rtsp_url(env, stream="stream1")),
        '  tapo_sub: ' + json.dumps(camera_rtsp_url(env, stream="stream2")),
        '',
    ])


def initialize_dirs(root: Path) -> None:
    for path in (
        root,
        root / "chronosnap",
        root / "chronosnap" / "captures",
        root / "chronosnap" / "timelapses",
        root / "chronosnap" / "state",
    ):
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
        if path.is_symlink() or not path.is_dir():
            raise OSError("RTSP hub data path must be a real directory")
        if os.name == "posix" and stat.S_IMODE(path.stat().st_mode) & 0o077:
            raise PermissionError("RTSP hub data directory must not be accessible to group or others")


def write_config(path: Path, content: str) -> None:
    # Never truncate an existing config: it may have user changes or credentials.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main() -> int:
    p = argparse.ArgumentParser(description="Create local-only go2rtc configuration")
    p.add_argument("--env-file", default=".env")
    p.add_argument("--output", default="data/rtsp-hub/go2rtc.yaml")
    args = p.parse_args()
    try:
        config = render_config(read_env(args.env_file))
        output = Path(args.output)
        initialize_dirs(output.parent)
        write_config(output, config)
        print("go2rtc local-only configuration created (secret contents not shown).")
        return 0
    except FileExistsError:
        print("Existing go2rtc config preserved. Remove or edit it manually if needed.", file=sys.stderr)
        return 2
    except (OSError, CameraConfigError):
        # Do not print arbitrary paths / exceptions that might contain credentials.
        print("Failed to generate go2rtc config. Check local .env and permissions.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
