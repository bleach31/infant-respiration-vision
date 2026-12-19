"""Probe local camera with ffprobe; video is not retained."""
import argparse
import json
import subprocess
import sys

from camera_common import CameraConfigError, camera_rtsp_url, read_env, safe_error


def main() -> int:
    parser = argparse.ArgumentParser(description="C236 RTSP probe (LAN only)")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--stream", choices=("stream1", "stream2"), default=None)
    args = parser.parse_args()
    try:
        env = read_env(args.env_file)
        url = camera_rtsp_url(env, args.stream)
        command = [
            "ffprobe", "-v", "error", "-rtsp_transport", "tcp", "-rw_timeout", "8000000",
            "-show_entries", "stream=index,codec_type,codec_name,width,height,avg_frame_rate",
            "-of", "json", "-i", url,
        ]
        # Secret-bearing URL is in local process arguments; do not run on shared hosts.
        result = subprocess.run(command, capture_output=True, text=True, timeout=20, check=False)
        if result.returncode:
            print("RTSP接続に失敗しました。カメラアカウント・IP・ネットワークを確認してください。", file=sys.stderr)
            if result.stderr:
                print(safe_error(result.stderr.strip(), url, env)[:800], file=sys.stderr)
            return 2
        streams = json.loads(result.stdout).get("streams", [])
        print(json.dumps({"ok": True, "stream": args.stream or env.get("TAPO_STREAM", "stream1"),
                          "tracks": streams}, ensure_ascii=False, indent=2))
        return 0 if any(s.get("codec_type") == "video" for s in streams) else 3
    except (CameraConfigError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
        print(f"接続診断エラー: {exc.__class__.__name__}", file=sys.stderr)
        return 2
    except FileNotFoundError:
        print("ffprobe が見つかりません。FFmpegをインストールしてください。", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
