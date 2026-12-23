"""Prepare private credentials offline, or start the unmodified motionEye server."""
import os
from pathlib import Path
import secrets
import sys

from argon2 import PasswordHasher, Type, extract_parameters

CONFIG = Path("/etc/motioneye")
MAIN = CONFIG / "motion.conf"
ACCESS = Path("/handoff/access.txt")  # Only mounted by the offline init command.


def create(path, content):
    with path.open("x", encoding="utf-8") as handle:
        handle.write(content)


def initialize():
    if any(CONFIG.iterdir()) or ACCESS.exists():
        raise SystemExit("Existing config or credentials: refusing to overwrite")
    admin, viewer = (secrets.token_urlsafe(24) for _ in range(2))
    create(ACCESS, f"admin: {admin}\nuser: {viewer}\n")
    create(CONFIG / "motioneye.conf", Path("/etc/motioneye.conf.sample").read_text())
    # No camera include in motion.conf: preset is disabled until explicitly enabled.
    create(CONFIG / "camera-1.conf", """# @id 1
camera_name Sleep timelapse
netcam_url rtsp://go2rtc:8554/tapo_sub
width 640
height 360
target_dir /var/lib/motioneye/Camera1
stream_localhost on
stream_port 9081
picture_output off
movie_output off
snapshot_interval 5
snapshot_filename %Y-%m-%d/%H-%M-%S
movie_codec mp4
""")
    hasher = PasswordHasher()
    create(MAIN, f"""# @admin_username admin
# @admin_password {hasher.hash(admin)}
# @normal_username user
# @normal_password {hasher.hash(viewer)}
webcontrol_localhost on
webcontrol_port 7999
webcontrol_interface 1
webcontrol_parms 2
""")


def serve():
    # Use the same parser as the app. Neither role may fall back to the empty
    # first-login credential (including after a missing/partially restored config).
    from motioneye import config, settings

    if not MAIN.is_file() or not (CONFIG / "motioneye.conf").is_file():
        raise SystemExit("Missing offline initialization; refusing to listen")
    settings.CONF_PATH = str(CONFIG)
    main = config.get_main()
    for role in ("admin", "normal"):
        value = main.get(f"@{role}_password", "")
        if not value or extract_parameters(value).type != Type.ID:
            raise SystemExit("Protected admin and viewer credentials are required")
    os.execl("/usr/local/bin/meyectl", "meyectl", "startserver", "-c", str(CONFIG / "motioneye.conf"))


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["init"]:
        initialize()
    elif sys.argv[1:] == ["serve"]:
        serve()
    else:
        raise SystemExit("Expected init or serve")
