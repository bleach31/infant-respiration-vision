"""Run the upstream TapoWeb app with trusted-LAN access controls."""
import hmac
import os
from urllib.parse import urlsplit

from flask import Response, jsonify, request

from app import app, main


def auth_mode():
    return os.environ.get("VIEWER_AUTH_MODE", "off").strip().lower()


def authorized():
    username = os.environ.get("VIEWER_AUTH_USER", "")
    password = os.environ.get("VIEWER_AUTH_PASSWORD", "")
    if not username or not password:
        return False
    auth = request.authorization
    if not auth or auth.type.lower() != "basic":
        return False
    return (hmac.compare_digest((auth.username or "").encode(), username.encode())
            & hmac.compare_digest((auth.password or "").encode(), password.encode()))


@app.get("/healthz")
def healthz():
    return jsonify(ok=True)


@app.before_request
def protect_viewer():
    if request.path == "/healthz":
        return None
    mode = auth_mode()
    if mode not in ("off", "basic"):
        return jsonify(error="Invalid viewer authentication mode"), 503
    if mode == "basic" and not authorized():
        return Response("Authentication required", 401, {
            "WWW-Authenticate": 'Basic realm="Camera Viewer", charset="UTF-8"',
            "Cache-Control": "no-store",
        })
    if request.headers.get("Sec-Fetch-Site") == "cross-site":
        return jsonify(error="Cross-site request rejected"), 403
    if request.path == "/api/session" and request.method != "GET":
        return jsonify(error="Configure the camera in the local environment"), 403
    if request.path.startswith(("/api/talk/", "/api/recordings")):
        return jsonify(error="This feature is disabled"), 403
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("Origin")
        if origin:
            parsed = urlsplit(origin)
            if parsed.scheme != request.scheme or parsed.netloc != request.host:
                return jsonify(error="Origin rejected"), 403
        if request.method in ("POST", "PATCH") and not request.is_json:
            if request.path not in ("/api/ptz/stop", "/api/stream/ensure"):
                return jsonify(error="JSON required"), 415
    return None


@app.after_request
def response_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


if __name__ == "__main__":
    if auth_mode() not in ("off", "basic"):
        raise SystemExit("Unsupported VIEWER_AUTH_MODE (expected off or basic)")
    if auth_mode() == "basic" and (not os.environ.get("VIEWER_AUTH_USER") or not os.environ.get("VIEWER_AUTH_PASSWORD")):
        raise SystemExit("Basic authentication requires credentials")
    main()
