"""Generate an untracked local config for upstream chrisirhc/breath-vis."""
import argparse
import json
import os
from pathlib import Path
import sys

from camera_common import CameraConfigError, camera_rtsp_url, read_env


def make_config(url: str) -> dict:
    # JSON is YAML 1.2 compatible, parsed by upstream PyYAML.
    return {
        "server": {"host": "127.0.0.1", "port": 8092,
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate private breath-vis config")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--output", default="data/breath-vis-config.yaml")
    args = parser.parse_args()
    try:
        env = read_env(args.env_file)
        config = make_config(camera_rtsp_url(env))
        path = Path(args.output)
        if path.exists():
            print("既存の設定ファイルは上書きしません。", file=sys.stderr)
            return 2
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fp:
            json.dump(config, fp, ensure_ascii=False, indent=2)
            fp.write("\n")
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
