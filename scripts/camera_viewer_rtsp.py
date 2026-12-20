"""Route TapoWeb video inputs through the existing go2rtc relay."""
from __future__ import annotations

import os


_STREAM_PATHS = {"stream1": "tapo_main", "stream2": "tapo_sub"}


def rtsp_url(_host: str, _port: int, _user: str, _password: str, stream: str) -> str:
    if os.environ.get("TAPO_RTSP_SOURCE") != "go2rtc":
        raise RuntimeError("Camera Viewer must use the configured go2rtc relay")
    try:
        relay_stream = _STREAM_PATHS[stream]
    except KeyError as exc:
        raise ValueError("Unsupported Tapo stream") from exc
    return f"rtsp://go2rtc:8554/{relay_stream}"
