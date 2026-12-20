"""Create an untracked local nightlight config from C236 camera settings.

This is glue, not an alternative implementation of the upstream tracker.
Secrets never appear in success output. Output is created mode 0600 and never
overwritten. Linux trial first.
"""
from __future__ import annotations

import argparse
import ipaddress
import os
from pathlib import Path
import sys

from camera_common import PRIVATE_NETWORKS, CameraConfigError, camera_rtsp_url, read_env


def render_config(camera_env: dict[str, str], state_dir: Path) -> str:
    """Generate minimal configuration compatible with upstream nightlight."""
    # Nightlight's parser removes unquoted trailing # comments.
    # URI credentials are percent-encoded by camera_rtsp_url().
    path = str(state_dir.resolve())
    if '"' in path or "\n" in path or "\r" in path:
        raise CameraConfigError("状態保存先のパスに利用できない文字があります")
    web_host = camera_env.get("WEB_HOST", "").strip()
    if web_host:
        try:
            host_ip = ipaddress.IPv4Address(web_host)
        except ipaddress.AddressValueError as exc:
            raise CameraConfigError("WEB_HOST はIPv4アドレスを指定してください") from exc
        if not any(host_ip in network for network in PRIVATE_NETWORKS):
            raise CameraConfigError("WEB_HOST はプライベートLANのIPv4アドレスのみ許可します")
    else:
        raise CameraConfigError("WEB_HOST を承認済み家庭内LANアドレスに設定してください")
    return "\n".join([
        "# Generated locally. Do not publish this file (contains camera credentials).",
        "# Configure CRIB_ROI after viewing the ROI preview.",
        "RTSP_URL=" + camera_rtsp_url(camera_env, stream="stream2"),
        "CRIB_ROI=0.10,0.05,0.90,0.95",
        "WEB_HOST=" + web_host,
        "WEB_PORT=8848",
        "RESP_ENABLED=1",
        'NIGHTLIGHT_STATE_DIR="' + path + '"',
        "MQTT_BROKER=",
        "",
    ])


def write_config(output: Path, text: str) -> None:
    if not output.parent.is_dir():
        raise CameraConfigError(
            "nightlightの配置先がありません。先に vendor/nightlight へcloneしてください"
        )
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fp:
            fp.write(text)
    except BaseException:
        output.unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate local nightlight .env")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--output", default="vendor/nightlight/.env")
    parser.add_argument("--state-dir", default="data/nightlight-state")
    args = parser.parse_args()
    try:
        camera_env = read_env(args.env_file)
        config = render_config(camera_env, Path(args.state_dir))
        path = Path(args.output)
        write_config(path, config)
        print(f"設定生成: {path}（秘密情報を含むため公開禁止）")
        return 0
    except FileExistsError:
        print("設定ファイルは既に存在します。上書きしません。", file=sys.stderr)
        return 2
    except (OSError, CameraConfigError) as exc:
        # Do not include arbitrary sensitive exception payload in logs.
        print(f"設定生成に失敗しました: {exc.__class__.__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
