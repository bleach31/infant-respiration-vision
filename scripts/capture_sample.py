"""Save a short private video-only RTSP sample on explicit command."""
import argparse
import datetime as dt
import os
from pathlib import Path
import subprocess
import sys

from camera_common import CameraConfigError, camera_rtsp_url, read_env, safe_error


def main() -> int:
    parser = argparse.ArgumentParser(description="Capture video-only C236 RTSP sample")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--seconds", type=int, default=20)
    parser.add_argument("--stream", choices=("stream1", "stream2"), default=None)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 60:
        parser.error("--seconds は1〜60秒")
    try:
        env = read_env(args.env_file)
        url = camera_rtsp_url(env, args.stream)
        output_dir = Path("data/samples")
        output_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = output_dir / f"c236_{stamp}.mkv"
        cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-rtsp_transport", "tcp",
            "-rw_timeout", "8000000", "-i", url, "-t", str(args.seconds),
            "-map", "0:v:0", "-an", "-c:v", "copy", "-f", "matroska", "-n", str(path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True,
                                timeout=args.seconds + 30, check=False)
        if result.returncode != 0:
            print("録画失敗: " + safe_error(result.stderr[-500:], url, env), file=sys.stderr)
            return 2
        if not path.is_file() or path.stat().st_size == 0:
            print("録画ファイルが空です", file=sys.stderr)
            return 3
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        print(f"録画完了: {path} ({path.stat().st_size:,} bytes) / 音声なし")
        return 0
    except (CameraConfigError, subprocess.TimeoutExpired):
        print("設定エラーまたは録画タイムアウト", file=sys.stderr)
        return 2
    except FileNotFoundError:
        print("ffmpeg が見つかりません。", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
