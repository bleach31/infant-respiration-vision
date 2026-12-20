"""Generate an untracked local config for upstream chrisirhc/breath-vis."""
import argparse
import ipaddress
import json
import os
import sys
from copy import deepcopy
from pathlib import Path

from camera_common import PRIVATE_NETWORKS, CameraConfigError, camera_rtsp_url, read_env


def make_config(url: str, web_host: str) -> dict:
    try:
        host_ip = ipaddress.IPv4Address(web_host)
    except ipaddress.AddressValueError as exc:
        raise CameraConfigError("WEB_HOST はIPv4アドレスを指定してください") from exc
    if not any(host_ip in network for network in PRIVATE_NETWORKS):
        raise CameraConfigError("WEB_HOST はプライベートLANのIPv4アドレスのみ許可します")
    # JSON is YAML 1.2 compatible, parsed by upstream PyYAML.
    return {
        "server": {"host": web_host, "port": 8092,
                   "jpeg_quality": 80, "max_output_width": 1280,
                   "idle_shutdown_seconds": 5.0, "stall_timeout_seconds": 8.0,
                   "max_clients_per_stream": 2},
        "streams": {
            "c236": {
                "url": url, "label": "Tapo C236 (local)",
                "roi": {"x": 0.25, "y": 0.20, "w": 0.50, "h": 0.60},
                "filter": {"pyramid_level": 1, "low_hz": 0.20, "high_hz": 0.85,
                           "gain": 45.0, "auto_gain": True, "noise_floor": 0.18,
                           "alpha": 0.60, "gross_motion_threshold": 6.5,
                           "keyframe_damp": 0.0, "spatial_blur_ksize": 5,
                           "display_mode": "phase", "show_roi_box": True,
                           "show_hud": False},
            }
        },
    }


def make_go2rtc_config(web_host: str) -> dict:
    config = make_config("rtsp://127.0.0.1:8554/tapo_main", web_host)
    main = config["streams"].pop("c236")
    main["label"] = "Tapo C236 Main (3K)"
    sub = deepcopy(main)
    sub["url"] = "rtsp://127.0.0.1:8554/tapo_sub"
    sub["label"] = "Tapo C236 Sub (360p)"
    config["streams"] = {"c236_main": main, "c236_sub": sub}
    return config


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate private breath-vis config")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--output", default="data/breath-vis-config.yaml")
    parser.add_argument(
        "--go2rtc-streams",
        action="store_true",
        help="Create selectable Main/Sub inputs through the local go2rtc relay",
    )
    args = parser.parse_args()
    try:
        env = read_env(args.env_file)
        web_host = env.get("WEB_HOST", "").strip()
        if not web_host:
            raise CameraConfigError("WEB_HOST を承認済み家庭内LANアドレスに設定してください")
        config = (
            make_go2rtc_config(web_host)
            if args.go2rtc_streams
            else make_config(camera_rtsp_url(env), web_host)
        )
        path = Path(args.output)
        if path.exists():
            print("既存の設定ファイルは上書きしません。", file=sys.stderr)
            return 2
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fp:
            json.dump(config, fp, ensure_ascii=False, indent=2)
            fp.write("\n")
        if args.go2rtc_streams:
            print(f"保存しました: {path} (ローカル専用・Git追加禁止)")
        else:
            print(f"保存しました: {path} (認証情報入り・Git追加禁止)")
        return 0
    except CameraConfigError as exc:
        print(f"設定エラー: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"ファイル生成失敗: {exc.__class__.__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
