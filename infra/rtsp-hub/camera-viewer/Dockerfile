# syntax=docker/dockerfile:1

FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TAPO_WEB_HOST=0.0.0.0 \
    TAPO_WEB_PORT=8080 \
    TAPO_RTSP_SOURCE=go2rtc \
    TAPO_RECORDINGS_DIR=/app/manual-recordings

WORKDIR /app

COPY infra/rtsp-hub/camera-viewer/requirements.lock /tmp/requirements.lock
COPY infra/rtsp-hub/camera-viewer/build-tools.lock /tmp/build-tools.lock
COPY third_party/TapoWeb/app.py \
     third_party/TapoWeb/camera.py \
     third_party/TapoWeb/manual_recordings.py \
     third_party/TapoWeb/recordings.py \
     third_party/TapoWeb/stream.py \
     third_party/TapoWeb/talk.py \
     third_party/TapoWeb/tapo_api.py \
     ./
COPY third_party/TapoWeb/static ./static
COPY third_party/TapoWeb/LICENSE /usr/share/licenses/TapoWeb/LICENSE
COPY infra/rtsp-hub/camera-viewer/tapoweb.patch /tmp/tapoweb.patch
COPY scripts/camera_viewer_rtsp.py ./viewer_rtsp.py
COPY infra/rtsp-hub/camera-viewer/serve_camera_viewer.py ./serve_camera_viewer.py

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
      ffmpeg=7:5.1.9-0+deb12u1 \
      tini=0.19.0-1+b3 \
      patch=2.7.6-7+deb12u1 \
    && python -m pip install --require-hashes -r /tmp/build-tools.lock \
    && python -m pip install --no-build-isolation --require-hashes -r /tmp/requirements.lock \
    && python -m pip uninstall -y setuptools wheel \
    && patch -p1 < /tmp/tapoweb.patch \
    && python -m py_compile app.py camera.py viewer_rtsp.py serve_camera_viewer.py \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin app \
    && mkdir -p /app/manual-recordings \
    && chown -R app:app /app \
    && apt-get purge -y patch \
    && rm -rf /var/lib/apt/lists/* /tmp/requirements.lock /tmp/build-tools.lock /tmp/tapoweb.patch

USER app

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=4)"

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python3", "serve_camera_viewer.py"]
