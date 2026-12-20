"""Create a private TapoWeb env file from the existing local camera settings."""
from __future__ import annotations

import argparse
import ipaddress
import os
from pathlib import Path
import re
import sys

from camera_common import PRIVATE_NETWORKS, CameraConfigError, read_env


RECORDINGS_DIR = Path("data/rtsp-hub/camera-viewer-recordings")


def _compose_env_value(value: str) -> str:
    if "\n" in value or "\r" in value:
        raise CameraConfigError("Camera credentials cannot contain newline characters")
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def render_env(source: dict[str, str]) -> str:
    host = source.get("TAPO_IP", "").strip()
    try:
        address = ipaddress.IPv4Address(host)
    except ipaddress.AddressValueError as exc:
        raise CameraConfigError("TAPO_IP must be a private IPv4 address") from exc
    if not any(address in network for network in PRIVATE_NETWORKS):
        raise CameraConfigError("TAPO_IP must be a private IPv4 address")

    username = source.get("TAPO_RTSP_USER", "")
    password = source.get("TAPO_RTSP_PASSWORD", "")
    if not username or not password or username == "CHANGE_ME" or password == "CHANGE_ME":
        raise CameraConfigError("Camera account credentials are not configured")

    stream = source.get("TAPO_STREAM", "stream1").strip() or "stream1"
    if stream not in {"stream1", "stream2"}:
        raise CameraConfigError("TAPO_STREAM must be stream1 or stream2")
    port_text = source.get("TAPO_ONVIF_PORT", "2020").strip() or "2020"
    if not re.fullmatch(r"[0-9]{1,5}", port_text) or not 1 <= int(port_text) <= 65535:
        raise CameraConfigError("TAPO_ONVIF_PORT must be a valid TCP port")

    values = (
        ("TAPO_HOST", str(address)),
        ("TAPO_USER", username),
        ("TAPO_PASS", password),
        ("TAPO_PORT", port_text),
        ("TAPO_STREAM", stream),
    )
    cloud_password = source.get("TAPO_CLOUD_PASS", "")
    if cloud_password:
        values += (("TAPO_CLOUD_PASS", cloud_password),)
    return "\n".join(f"{key}={_compose_env_value(value)}" for key, value in values) + "\n"


def ensure_private_recordings_dir(path: Path = RECORDINGS_DIR) -> None:
    for directory in reversed((path, *path.parents)):
        if directory == Path("."):
            continue
        if directory.is_symlink():
            raise OSError("Camera Viewer data directories must not be symlinks")
        if not directory.exists():
            directory.mkdir(mode=0o700)
    if not path.is_dir():
        raise OSError("Camera Viewer recordings path must be a directory")
    info = path.stat()
    if os.name == "posix" and (info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise PermissionError("Camera Viewer recordings directory must be private and user-owned")


def write_env(path: Path, content: str) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.parent.is_symlink() or not path.parent.is_dir():
        raise OSError("Camera Viewer config directory must be a real directory")
    if os.name == "posix" and path.parent.stat().st_mode & 0o077:
        raise PermissionError("Camera Viewer config directory must be private")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate private Camera Viewer settings")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--output", default="data/rtsp-hub/camera-viewer.env")
    args = parser.parse_args()
    try:
        content = render_env(read_env(args.env_file))
        ensure_private_recordings_dir()
        write_env(Path(args.output), content)
        print(f"Private Camera Viewer settings created: {args.output}")
        return 0
    except FileExistsError:
        print("Existing Camera Viewer settings preserved; refusing to overwrite.", file=sys.stderr)
        return 2
    except (OSError, CameraConfigError) as exc:
        print(f"Camera Viewer settings were not created: {exc.__class__.__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
