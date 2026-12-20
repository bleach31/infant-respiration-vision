"""Create a private, persistent HTTP Basic credential for Camera Viewer."""
import argparse
import os
from pathlib import Path
import secrets


def create_access(path):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        output.write("VIEWER_AUTH_USER=viewer\n")
        output.write(f"VIEWER_AUTH_PASSWORD={secrets.token_urlsafe(32)}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="data/rtsp-hub/camera-viewer-access.env")
    args = parser.parse_args()
    try:
        create_access(Path(args.output))
    except FileExistsError:
        raise SystemExit("Existing access settings preserved")
    print("Private Camera Viewer access settings created")
