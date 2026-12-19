"""Local-only Tapo C236 camera connection helpers (stdlib only)."""
from __future__ import annotations

import ipaddress
import os
import re
from pathlib import Path
from urllib.parse import quote

PRIVATE_NETWORKS = tuple(ipaddress.ip_network(v) for v in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"
))
KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


class CameraConfigError(ValueError):
    pass


def read_env(path: str | Path = ".env") -> dict[str, str]:
    """Read KEY=VALUE without expanding or executing shell expressions."""
    env = dict(os.environ)
    p = Path(path)
    if not p.is_file():
        raise CameraConfigError(f"設定ファイルがありません: {p} (.env.example をコピーしてください)")
    for lineno, raw in enumerate(p.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise CameraConfigError(f"{p}:{lineno}: KEY=VALUE 形式ではありません")
        key, val = line.split("=", 1)
        key = key.strip()
        if not KEY_RE.fullmatch(key):
            raise CameraConfigError(f"{p}:{lineno}: キーの形式が不正です")
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        env[key] = val
    return env


def camera_rtsp_url(env: dict[str, str], stream: str | None = None) -> str:
    address = env.get("TAPO_IP", "").strip()
    try:
        ip = ipaddress.IPv4Address(address)
    except ipaddress.AddressValueError as exc:
        raise CameraConfigError("TAPO_IP には家庭内LANのIPv4アドレスを指定してください") from exc
    if not any(ip in net for net in PRIVATE_NETWORKS):
        raise CameraConfigError("RFC1918プライベートIPv4のみ許可します")
    username = env.get("TAPO_RTSP_USER", "")
    password = env.get("TAPO_RTSP_PASSWORD", "")
    if not username or not password or username == "CHANGE_ME" or password == "CHANGE_ME":
        raise CameraConfigError("TAPO_RTSP_USER / TAPO_RTSP_PASSWORD を設定してください")
    chosen = stream or env.get("TAPO_STREAM", "stream1")
    if chosen not in ("stream1", "stream2"):
        raise CameraConfigError("TAPO_STREAM は stream1 または stream2 のみ")
    return f"rtsp://{quote(username, safe='')}:{quote(password, safe='')}@{ip}:554/{chosen}"


def safe_error(value: str, url: str, env: dict[str, str]) -> str:
    """Remove RTSP credentials from ffmpeg diagnostic text."""
    cleaned = value.replace(url, "<RTSP_URL_REDACTED>")
    for field in ("TAPO_RTSP_PASSWORD", "TAPO_RTSP_USER"):
        secret = env.get(field, "")
        if secret:
            cleaned = cleaned.replace(quote(secret, safe=""), "<REDACTED>")
            cleaned = cleaned.replace(secret, "<REDACTED>")
    return cleaned
