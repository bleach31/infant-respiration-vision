"""LAN-bound controls for the isolated OSS services."""
from __future__ import annotations

import grp
import ipaddress
import json
import os
import shlex
import shutil
import signal
import stat
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CONFIG_PATH = DATA / "breath-vis-go2rtc-dual.yaml"
CONTROL_DIR = DATA / "breath-vis-control"
STATE_PATH = CONTROL_DIR / "process.json"
LOG_PATH = CONTROL_DIR / "breath-vis.log"
PROJECT_DIR = ROOT / "vendor" / "breath-vis"
APP_EXECUTABLE = PROJECT_DIR / ".venv" / "bin" / "breath-vis"
NIGHTLIGHT_DIR = ROOT / "vendor" / "nightlight"
NIGHTLIGHT_ENV = NIGHTLIGHT_DIR / ".env"
NIGHTLIGHT_PYTHON = NIGHTLIGHT_DIR / ".venv" / "bin" / "python"
OSS_CONTROL_DIR = DATA / "oss-service-control"
NIGHTLIGHT_LOGS = {
    "nightlight.tracker": OSS_CONTROL_DIR / "nightlight-tracker.log",
    "nightlight.web": OSS_CONTROL_DIR / "nightlight-web.log",
}
NIGHTLIGHT_RAM_DIR = Path("/dev/shm") / f"nightlight-controller-{os.getuid()}"
COMPOSE_FILE = ROOT / "infra" / "rtsp-hub" / "compose.yaml"
COMPOSE_ENV = DATA / "rtsp-hub" / "compose.env"
CONTROL_PORT = 8093
APP_PORT = 8092
NIGHTLIGHT_PORT = 8848
CHRONOSNAP_PORT = 18088
CAMERA_VIEWER_PORT = 18089
MOTIONEYE_PORT = 18090
FAST_TIMELAPSE_PORT = 18091
NIGHTLIGHT_MODULES = {"nightlight.tracker", "nightlight.web"}
SAFE_NIGHTLIGHT_GROUP_COMMANDS = {"bash", "sh", "sleep"}
EXPECTED_URLS = {
    "c236_main": "rtsp://127.0.0.1:8554/tapo_main",
    "c236_sub": "rtsp://127.0.0.1:8554/tapo_sub",
}


class ControlError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class ControllerSettings:
    host: str
    app_port: int


@dataclass(frozen=True)
class NightlightSettings:
    host: str
    app_port: int


@dataclass(frozen=True)
class NightlightProcessInfo:
    pid: int
    process_group: int
    start_ticks: int
    module: str
    cwd: Path
    isolated: bool
    debug_frames_temporary: bool


def _read_assignment(path: Path, key: str) -> str:
    if not path.is_file():
        raise RuntimeError(f"Required local settings file is missing: {path.name}")
    values = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{key}="):
            values.append(line.partition("=")[2].strip().strip("\"'"))
    if len(values) != 1 or not values[0]:
        raise RuntimeError(f"Expected exactly one {key} value in {path.name}")
    return values[0]


def load_nightlight_settings(lan_bind_ip: str) -> NightlightSettings:
    if NIGHTLIGHT_ENV.is_symlink() or not NIGHTLIGHT_ENV.is_file():
        raise RuntimeError("Nightlight local settings file is missing or unsafe")
    if stat.S_IMODE(NIGHTLIGHT_ENV.stat().st_mode) & 0o077:
        raise RuntimeError("Nightlight local settings permissions must be private")
    if not NIGHTLIGHT_PYTHON.is_file() or not os.access(NIGHTLIGHT_PYTHON, os.X_OK):
        raise RuntimeError("The isolated nightlight venv is not ready")
    try:
        host = str(ipaddress.IPv4Address(_read_assignment(NIGHTLIGHT_ENV, "WEB_HOST")))
        port = int(_read_assignment(NIGHTLIGHT_ENV, "WEB_PORT"))
    except (ValueError, RuntimeError) as exc:
        raise RuntimeError("Nightlight Web UI settings are invalid") from exc
    if host != lan_bind_ip or port != NIGHTLIGHT_PORT:
        raise RuntimeError("Nightlight Web UI must use the configured LAN address and port")
    if not ipaddress.IPv4Address(host).is_private:
        raise RuntimeError("Nightlight Web UI must bind to a private LAN address")
    return NightlightSettings(host=host, app_port=port)


def build_nightlight_process_env(
    base_env: dict[str, str],
    debug_file: Path,
    capture_flag: Path,
) -> dict[str, str]:
    env = base_env.copy()
    env["NIGHTLIGHT_ENV_FILE"] = str(NIGHTLIGHT_ENV)
    env["DEBUG_FILE"] = str(debug_file)
    env["CAPTURE_FLAG"] = str(capture_flag)
    return env


def validate_config(config: dict, lan_bind_ip: str) -> ControllerSettings:
    try:
        host = str(ipaddress.IPv4Address(config["server"]["host"]))
        app_port = int(config["server"]["port"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("breath-vis config has an invalid server address") from exc
    address = ipaddress.IPv4Address(host)
    if not address.is_private or address.is_loopback or address.is_unspecified:
        raise RuntimeError("breath-vis must bind to the configured private LAN address")
    if host != lan_bind_ip or app_port != APP_PORT:
        raise RuntimeError("breath-vis bind settings do not match the local LAN settings")
    streams = config.get("streams")
    if not isinstance(streams, dict) or set(streams) != set(EXPECTED_URLS):
        raise RuntimeError("breath-vis config must contain exactly the Main and Sub relay streams")
    for name, expected_url in EXPECTED_URLS.items():
        stream = streams.get(name)
        if not isinstance(stream, dict) or stream.get("url") != expected_url:
            raise RuntimeError(f"breath-vis {name} must use its host-local go2rtc relay URL")
    return ControllerSettings(host=host, app_port=app_port)


def load_settings() -> ControllerSettings:
    lan_bind_ip = _read_assignment(DATA / "rtsp-hub" / "compose.env", "LAN_BIND_IP")
    if CONFIG_PATH.is_symlink() or not CONFIG_PATH.is_file():
        raise RuntimeError("Private dual-stream breath-vis config is missing or unsafe")
    if stat.S_IMODE(CONFIG_PATH.stat().st_mode) & 0o077:
        raise RuntimeError("breath-vis config permissions must be 0600")
    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("Private breath-vis config could not be read") from exc
    settings = validate_config(config, lan_bind_ip)
    if not APP_EXECUTABLE.is_file() or not os.access(APP_EXECUTABLE, os.X_OK):
        raise RuntimeError("The isolated breath-vis entrypoint is not ready; sync its locked uv environment")
    return settings


def _process_info(pid: int) -> tuple[int, int, str] | None:
    try:
        raw_stat = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
        command = Path(f"/proc/{pid}/cmdline").read_bytes()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ControlError(500, "Cannot verify the managed breath-vis process") from exc
    _, separator, tail = raw_stat.rpartition(") ")
    if not separator:
        raise ControlError(500, "Cannot verify the managed breath-vis process")
    fields = tail.split()
    if not fields or fields[0] in {"Z", "X"}:
        return None
    try:
        process_group = int(fields[2])
        start_ticks = int(fields[19])
    except (IndexError, ValueError) as exc:
        raise ControlError(500, "Cannot verify the managed breath-vis process") from exc
    command_line = command.replace(b"\0", b" ").decode("utf-8", errors="replace")
    return process_group, start_ticks, command_line


def _group_has_live_processes(process_group: int) -> bool:
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            fields = entry.joinpath("stat").read_text(encoding="ascii").rpartition(") ")[2].split()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise ControlError(500, "Cannot verify the breath-vis process group") from exc
        if len(fields) > 2 and fields[0] not in {"Z", "X"}:
            try:
                if int(fields[2]) == process_group:
                    return True
            except ValueError as exc:
                raise ControlError(500, "Cannot verify the breath-vis process group") from exc
    return False


class BreathVisProcess:
    def __init__(self, settings: ControllerSettings):
        self.settings = settings
        self.lock = threading.RLock()
        self.child: subprocess.Popen | None = None
        if CONTROL_DIR.is_symlink():
            raise RuntimeError("breath-vis controller data directory must not be a symlink")
        CONTROL_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not CONTROL_DIR.is_dir() or stat.S_IMODE(CONTROL_DIR.stat().st_mode) & 0o077:
            raise RuntimeError("breath-vis controller data directory must be private")
        if STATE_PATH.is_symlink() or LOG_PATH.is_symlink():
            raise RuntimeError("breath-vis controller files must not be symlinks")
        for path in (STATE_PATH, LOG_PATH):
            if path.exists() and not path.is_file():
                raise RuntimeError("breath-vis controller files must be regular files")

    def _health(self) -> bool:
        try:
            with urlopen(
                f"http://{self.settings.host}:{self.settings.app_port}/healthz",
                timeout=0.8,
            ) as response:
                body = json.loads(response.read())
            return response.status == 200 and body.get("status") == "ok"
        except (URLError, TimeoutError, json.JSONDecodeError):
            return False

    def _managed_pid(self) -> int | None:
        if not STATE_PATH.exists() and not STATE_PATH.is_symlink():
            return None
        if STATE_PATH.is_symlink() or stat.S_IMODE(STATE_PATH.stat().st_mode) & 0o077:
            raise ControlError(500, "breath-vis controller state file is unsafe")
        try:
            record = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            pid = int(record["pid"])
            start_ticks_expected = int(record["start_ticks"])
            process_group_expected = int(record["process_group"])
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise ControlError(500, "breath-vis controller state file is invalid") from exc
        info = _process_info(pid)
        if info is None:
            STATE_PATH.unlink(missing_ok=True)
            return None
        process_group, start_ticks, command_line = info
        if start_ticks != start_ticks_expected:
            STATE_PATH.unlink(missing_ok=True)
            return None
        if process_group != process_group_expected or process_group != pid:
            raise ControlError(500, "Managed breath-vis process group does not match its saved state")
        if str(APP_EXECUTABLE) not in command_line or str(CONFIG_PATH) not in command_line:
            raise ControlError(500, "Managed breath-vis command does not match the configured app")
        return pid

    def _write_state(self, pid: int, start_ticks: int, process_group: int) -> None:
        if STATE_PATH.is_symlink():
            raise ControlError(500, "breath-vis controller state file is unsafe")
        fd, temp_name = tempfile.mkstemp(prefix=".process-", dir=CONTROL_DIR)
        temp_path = Path(temp_name)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(
                    {"pid": pid, "start_ticks": start_ticks, "process_group": process_group},
                    handle,
                )
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, STATE_PATH)
        finally:
            temp_path.unlink(missing_ok=True)

    def _terminate_child(self, child: subprocess.Popen, timeout: float = 2) -> None:
        try:
            os.killpg(child.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                child.wait(timeout=timeout)
            except subprocess.TimeoutExpired as exc:
                raise ControlError(500, "Could not clean up the failed breath-vis process") from exc
        if _group_has_live_processes(child.pid):
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline and _group_has_live_processes(child.pid):
                time.sleep(0.1)
            if _group_has_live_processes(child.pid):
                raise ControlError(500, "Could not clean up the failed breath-vis process")
        self.child = None

    def status(self) -> dict:
        with self.lock:
            pid = self._managed_pid()
            if self.child is not None and self.child.poll() is not None:
                self.child = None
            health = self._health()
            if pid is not None:
                state = "running" if health else "starting"
            elif health:
                state = "external"
            else:
                state = "stopped"
            return {
                "state": state,
                "health": "ok" if health else "unavailable",
                "can_start": state == "stopped",
                "can_stop": pid is not None,
                "inputs": ["Main · 3K", "Sub · 360p"],
            }

    def start(self) -> dict:
        with self.lock:
            pid = self._managed_pid()
            if pid is not None:
                return self.status()
            if self._health():
                raise ControlError(409, "breath-vis is running outside this controller")
            try:
                log_fd = os.open(
                    LOG_PATH,
                    os.O_WRONLY | os.O_CREAT | os.O_APPEND,
                    0o600,
                )
            except OSError as exc:
                raise ControlError(500, "Cannot open the private breath-vis log") from exc
            if stat.S_IMODE(os.fstat(log_fd).st_mode) & 0o077:
                os.close(log_fd)
                raise ControlError(500, "breath-vis log permissions must be private")
            try:
                with os.fdopen(log_fd, "ab", buffering=0) as log:
                    process = subprocess.Popen(
                        [
                            str(APP_EXECUTABLE),
                            "--config",
                            str(CONFIG_PATH),
                        ],
                        cwd=PROJECT_DIR,
                        stdin=subprocess.DEVNULL,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        start_new_session=True,
                        close_fds=True,
                    )
            except OSError as exc:
                raise ControlError(500, "Could not start the isolated breath-vis app") from exc
            self.child = process

            deadline = time.monotonic() + 3
            process_info = None
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    self.child = None
                    raise ControlError(502, "breath-vis exited during startup; check its private log")
                try:
                    process_info = _process_info(process.pid)
                except ControlError:
                    self._terminate_child(process)
                    raise
                if process_info is not None:
                    process_group, start_ticks, command_line = process_info
                    if (
                        process_group == process.pid
                        and str(APP_EXECUTABLE) in command_line
                        and str(CONFIG_PATH) in command_line
                    ):
                        try:
                            self._write_state(process.pid, start_ticks, process_group)
                        except (ControlError, OSError) as exc:
                            self._terminate_child(process)
                            raise ControlError(500, "Could not save private breath-vis process state") from exc
                        break
                time.sleep(0.05)
            else:
                self._terminate_child(process)
                raise ControlError(502, "Could not verify the breath-vis process after startup")

            deadline = time.monotonic() + 12
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    STATE_PATH.unlink(missing_ok=True)
                    self.child = None
                    raise ControlError(502, "breath-vis exited during startup; check its private log")
                if self._health():
                    return self.status()
                time.sleep(0.25)
            return self.status()

    def stop(self) -> dict:
        with self.lock:
            pid = self._managed_pid()
            if pid is None:
                if self.child is not None and self.child.poll() is not None:
                    self.child = None
                if self._health():
                    raise ControlError(409, "breath-vis is running outside this controller")
                return self.status()
            child = self.child if self.child is not None and self.child.pid == pid else None
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                STATE_PATH.unlink(missing_ok=True)
                return self.status()
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                if child is not None:
                    try:
                        child.wait(timeout=0.1)
                    except subprocess.TimeoutExpired:
                        pass
                if not _group_has_live_processes(pid):
                    break
            else:
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    if child is not None:
                        try:
                            child.wait(timeout=0.1)
                        except subprocess.TimeoutExpired:
                            pass
                    if not _group_has_live_processes(pid):
                        break
                else:
                    raise ControlError(500, "breath-vis did not stop; check its private log")
            STATE_PATH.unlink(missing_ok=True)
            if child is not None:
                child.poll()
                self.child = None
            if self._health():
                raise ControlError(500, "breath-vis still responds after its managed process stopped")
            return self.status()


def compose_command(
    action: str, docker_path: str = "docker", service: str = "chronosnap"
) -> list[str]:
    profiles = {"chronosnap": "timelapse", "camera-viewer": "camera-viewer", "motioneye": "motioneye", "chronosnap-5s": "chronosnap-5s"}
    if service not in profiles:
        raise ValueError("Unsupported Compose service")
    prefix = [
        docker_path, "compose", "--env-file", str(COMPOSE_ENV),
        "-f", str(COMPOSE_FILE), "--profile", profiles[service],
    ]
    if action == "status":
        return prefix + ["ps", "--all", "--format", "{{.State}}", service]
    if action == "start":
        if service in {"camera-viewer", "motioneye", "chronosnap-5s"}:
            return prefix + ["up", "-d", "--no-deps", "--no-build", "--pull", "never", service]
        return prefix + ["up", "-d", service]
    if action == "stop":
        return prefix + ["stop", service]
    raise ValueError("Unsupported Compose action")


class ComposeWebService:
    def __init__(self, host: str, service: str, port: int, health_path: str, label: str):
        self.host = host
        self.service = service
        self.port = port
        self.health_path = health_path
        self.label = label
        self.lock = threading.RLock()

    def _health(self) -> bool:
        try:
            with urlopen(f"http://{self.host}:{self.port}{self.health_path}", timeout=1) as response:
                return response.status == 200
        except (URLError, TimeoutError):
            return False

    def _compose(self, action: str) -> str:
        docker_path = shutil.which("docker")
        if not docker_path:
            raise ControlError(503, "Docker CLI is unavailable")
        command = compose_command(action, docker_path, self.service)
        try:
            docker_gid = grp.getgrnam("docker").gr_gid
        except KeyError:
            docker_gid = None
        if docker_gid is not None and docker_gid not in ({os.getegid()} | set(os.getgroups())):
            sg_path = shutil.which("sg")
            if not sg_path:
                raise ControlError(503, "Docker group access is unavailable")
            command = [sg_path, "docker", "-c", shlex.join(command)]
        compose_env = os.environ.copy()
        compose_env["HOST_UID"] = str(os.getuid())
        compose_env["HOST_GID"] = str(os.getgid())
        try:
            result = subprocess.run(
                command,
                cwd=ROOT,
                env=compose_env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=60 if action != "status" else 10,
                check=False,
            )
        except FileNotFoundError as exc:
            raise ControlError(503, "Docker Compose executable is unavailable") from exc
        except subprocess.TimeoutExpired as exc:
            raise ControlError(504, "Docker Compose command timed out") from exc
        if result.returncode != 0:
            raise ControlError(
                503,
                f"Docker Compose {action} failed with exit status {result.returncode}",
            )
        return result.stdout.strip()

    def status(self) -> dict:
        with self.lock:
            raw_state = self._compose("status")
            if not raw_state:
                compose_state = "stopped"
            elif raw_state in {"running", "created", "exited", "restarting", "paused", "dead"}:
                compose_state = raw_state
            else:
                raise ControlError(502, f"Docker Compose returned an unknown {self.label} state")

            health = self._health()
            if compose_state == "running":
                state = "running" if health else "starting"
            elif health:
                state = "external"
            else:
                state = "stopped"
            return {
                "state": state,
                "health": "ok" if health else "unavailable",
                "can_start": state in {"stopped"},
                "can_stop": compose_state in {"running", "restarting", "paused"},
            }

    def start(self) -> dict:
        with self.lock:
            current = self.status()
            if current["state"] in {"running", "starting"}:
                return current
            if current["state"] == "external":
                raise ControlError(409, f"{self.label} is running outside this Compose project")
            self._compose("start")
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                current = self.status()
                if current["state"] in {"running", "external"}:
                    return current
                time.sleep(0.5)
            return self.status()

    def stop(self) -> dict:
        with self.lock:
            current = self.status()
            if not current["can_stop"]:
                return current
            self._compose("stop")
            return self.status()


class ChronoSnapService(ComposeWebService):
    def __init__(self, host: str):
        super().__init__(host, "chronosnap", CHRONOSNAP_PORT, "/", "ChronoSnap")


def _nightlight_process_info(entry: Path) -> NightlightProcessInfo | None:
    try:
        raw_stat = entry.joinpath("stat").read_text(encoding="ascii")
        args = [
            item.decode("utf-8", errors="replace")
            for item in entry.joinpath("cmdline").read_bytes().split(b"\0")
            if item
        ]
    except FileNotFoundError:
        return None
    except PermissionError:
        return None
    except OSError as exc:
        raise ControlError(500, "Cannot verify nightlight processes") from exc

    _, separator, tail = raw_stat.rpartition(") ")
    if not separator:
        raise ControlError(500, "Cannot verify nightlight processes")
    fields = tail.split()
    if not fields or fields[0] in {"Z", "X"}:
        return None
    try:
        pid = int(entry.name)
        process_group = int(fields[2])
        start_ticks = int(fields[19])
    except (IndexError, ValueError) as exc:
        raise ControlError(500, "Cannot verify nightlight processes") from exc

    module = next(
        (
            name
            for name in NIGHTLIGHT_MODULES
            if len(args) >= 3 and args[1:3] == ["-m", name]
        ),
        None,
    )
    if module is None:
        return None
    try:
        cwd = Path(os.readlink(entry / "cwd"))
    except (FileNotFoundError, PermissionError):
        return None
    except OSError as exc:
        raise ControlError(500, "Cannot verify the nightlight working directory") from exc
    if cwd != NIGHTLIGHT_DIR:
        return None
    isolated = bool(args) and args[0] == str(NIGHTLIGHT_PYTHON)
    try:
        environment = entry.joinpath("environ").read_bytes().split(b"\0")
    except OSError:
        environment = []
    expected_debug_path = str(NIGHTLIGHT_RAM_DIR / "debug.jpg").encode()
    debug_frames_temporary = any(
        variable == b"DEBUG_FILE=" + expected_debug_path for variable in environment
    )
    return NightlightProcessInfo(
        pid,
        process_group,
        start_ticks,
        module,
        cwd,
        isolated,
        debug_frames_temporary,
    )


class NightlightService:
    def __init__(self, settings: NightlightSettings):
        self.settings = settings
        self.lock = threading.RLock()
        self.children: dict[int, subprocess.Popen] = {}
        self._prepare_control_dir()

    def _prepare_control_dir(self) -> None:
        if OSS_CONTROL_DIR.is_symlink():
            raise RuntimeError("OSS service control data directory must not be a symlink")
        OSS_CONTROL_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not OSS_CONTROL_DIR.is_dir() or stat.S_IMODE(OSS_CONTROL_DIR.stat().st_mode) & 0o077:
            raise RuntimeError("OSS service control data directory must be private")
        for path in NIGHTLIGHT_LOGS.values():
            if path.is_symlink() or (path.exists() and not path.is_file()):
                raise RuntimeError("Nightlight controller logs must be regular files")

    def _health(self) -> bool:
        try:
            with urlopen(
                f"http://{self.settings.host}:{self.settings.app_port}/",
                timeout=0.8,
            ) as response:
                return response.status == 200
        except (URLError, TimeoutError):
            return False

    def _processes(self) -> dict[str, list[NightlightProcessInfo]]:
        processes = {module: [] for module in NIGHTLIGHT_MODULES}
        try:
            entries = tuple(Path("/proc").iterdir())
        except OSError as exc:
            raise ControlError(500, "Cannot inspect local nightlight processes") from exc
        for entry in entries:
            if not entry.name.isdigit():
                continue
            process = _nightlight_process_info(entry)
            if process is not None:
                processes[process.module].append(process)
        return processes

    def _group_is_safe(self, process_group: int) -> bool:
        found_service = False
        try:
            entries = tuple(Path("/proc").iterdir())
        except OSError as exc:
            raise ControlError(500, "Cannot verify the nightlight process group") from exc
        for entry in entries:
            if not entry.name.isdigit():
                continue
            try:
                raw_stat = entry.joinpath("stat").read_text(encoding="ascii")
                _, separator, tail = raw_stat.rpartition(") ")
                if not separator:
                    raise ControlError(500, "Cannot verify the nightlight process group")
                fields = tail.split()
                if not fields or fields[0] in {"Z", "X"}:
                    continue
                if int(fields[2]) != process_group:
                    continue
                process = _nightlight_process_info(entry)
                if process is not None:
                    found_service = True
                    continue
                command = entry.joinpath("comm").read_text(encoding="utf-8").strip()
                if command not in SAFE_NIGHTLIGHT_GROUP_COMMANDS:
                    return False
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise ControlError(500, "Cannot verify the nightlight process group") from exc
            except ValueError as exc:
                raise ControlError(500, "Cannot verify the nightlight process group") from exc
        return found_service

    def _groups_are_safe(self, processes: dict[str, list[NightlightProcessInfo]]) -> bool:
        groups = {item.process_group for items in processes.values() for item in items}
        return all(self._group_is_safe(group) for group in groups)

    def _ram_paths(self) -> tuple[Path, Path, Path]:
        root = Path("/dev/shm")
        if not root.is_dir() or not root.is_mount():
            raise ControlError(503, "A mounted /dev/shm tmpfs is required for nightlight debug frames")
        if NIGHTLIGHT_RAM_DIR.is_symlink():
            raise ControlError(500, "Nightlight temporary directory must not be a symlink")
        NIGHTLIGHT_RAM_DIR.mkdir(mode=0o700, exist_ok=True)
        if stat.S_IMODE(NIGHTLIGHT_RAM_DIR.stat().st_mode) & 0o077:
            raise ControlError(500, "Nightlight temporary directory must be private")
        paths = (
            NIGHTLIGHT_RAM_DIR / "debug.jpg",
            NIGHTLIGHT_RAM_DIR / "debug.jpg.tmp",
            NIGHTLIGHT_RAM_DIR / "capture_reference",
        )
        for path in paths:
            if path.is_symlink() or (path.exists() and not path.is_file()):
                raise ControlError(500, "Nightlight temporary files must be regular files")
        if paths[2].exists():
            raise ControlError(409, "Nightlight has a pending temporary reference-capture request")
        return paths

    def _open_log(self, module: str):
        path = NIGHTLIGHT_LOGS[module]
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        except OSError as exc:
            raise ControlError(500, "Cannot open the private nightlight log") from exc
        if stat.S_IMODE(os.fstat(fd).st_mode) & 0o077:
            os.close(fd)
            raise ControlError(500, "Nightlight log permissions must be private")
        return os.fdopen(fd, "ab", buffering=0)

    def _launch(self, module: str, debug_file: Path, capture_flag: Path) -> subprocess.Popen:
        env = build_nightlight_process_env(os.environ, debug_file, capture_flag)
        try:
            log = self._open_log(module)
            process = subprocess.Popen(
                [str(NIGHTLIGHT_PYTHON), "-m", module],
                cwd=NIGHTLIGHT_DIR,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                close_fds=True,
            )
        except OSError as exc:
            raise ControlError(500, f"Could not start isolated {module}") from exc
        finally:
            if "log" in locals():
                log.close()
        self.children[process.pid] = process

        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if process.poll() is not None:
                self.children.pop(process.pid, None)
                raise ControlError(502, f"{module} exited during startup; check its private log")
            try:
                info = _process_info(process.pid)
            except ControlError:
                self._terminate(process)
                raise
            if info is not None:
                group, _, command_line = info
                if (
                    group == process.pid
                    and str(NIGHTLIGHT_PYTHON) in command_line
                    and f"-m {module}" in command_line
                ):
                    return process
            time.sleep(0.05)
        self._terminate(process)
        raise ControlError(502, f"Could not verify the {module} process after startup")

    def _terminate(self, process: subprocess.Popen) -> None:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired as exc:
                raise ControlError(500, "Could not stop the failed nightlight process") from exc
        self.children.pop(process.pid, None)

    def status(self) -> dict:
        with self.lock:
            processes = self._processes()
            tracker_running = bool(processes["nightlight.tracker"])
            web_running = bool(processes["nightlight.web"])
            health = self._health()
            if tracker_running and web_running:
                state = "running" if health else "starting"
            elif tracker_running or web_running:
                state = "partial"
            elif health:
                state = "external"
            else:
                state = "stopped"
            can_stop = bool(tracker_running or web_running) and self._groups_are_safe(processes)
            active_processes = [item for items in processes.values() for item in items]
            can_start = state == "stopped" or (
                state == "partial"
                and can_stop
                and not (tracker_running and web_running)
                and (web_running or not health)
            )
            isolation = (
                "dedicated-venv"
                if active_processes and all(item.isolated for item in active_processes)
                else "unverified" if active_processes else "not-running"
            )
            return {
                "state": state,
                "health": "ok" if health else "unavailable",
                "can_start": can_start,
                "can_stop": can_stop,
                "components": {"tracker": tracker_running, "web": web_running},
                "isolation": isolation,
                "debug_frames": (
                    "temporary"
                    if active_processes and all(item.debug_frames_temporary for item in active_processes)
                    else "persistent-or-unverified" if active_processes else "not-running"
                ),
            }

    def start(self) -> dict:
        with self.lock:
            processes = self._processes()
            current = self.status()
            if current["state"] == "external":
                raise ControlError(409, "nightlight is running outside this controller")
            if current["state"] in {"running", "starting"}:
                return current
            if current["health"] == "ok" and not processes["nightlight.web"]:
                raise ControlError(409, "nightlight Web UI responds outside the managed process")
            if any(processes.values()) and not self._groups_are_safe(processes):
                raise ControlError(409, "Existing nightlight processes are not safe to manage")
            debug_file, _, capture_flag = self._ram_paths()
            missing_modules = NIGHTLIGHT_MODULES - {
                name for name, items in processes.items() if items
            }
            if not missing_modules:
                return current
            launched: list[subprocess.Popen] = []
            try:
                for module in sorted(missing_modules):
                    launched.append(self._launch(module, debug_file, capture_flag))
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline:
                    current = self.status()
                    if current["state"] == "running":
                        return current
                    if any(process.poll() is not None for process in launched):
                        raise ControlError(
                            502,
                            "nightlight exited during startup; check its private logs",
                        )
                    time.sleep(0.25)
                return self.status()
            except ControlError:
                for process in reversed(launched):
                    if process.poll() is None:
                        self._terminate(process)
                if not any(self._processes().values()):
                    for name in ("debug.jpg", "debug.jpg.tmp", "capture_reference"):
                        path = NIGHTLIGHT_RAM_DIR / name
                        if path.is_file() and not path.is_symlink():
                            path.unlink()
                raise

    def stop(self) -> dict:
        with self.lock:
            processes = self._processes()
            if not any(processes.values()):
                if self._health():
                    raise ControlError(409, "nightlight is running outside this controller")
                return self.status()
            if not self._groups_are_safe(processes):
                raise ControlError(409, "Existing nightlight process groups are not safe to stop")

            groups = {item.process_group for items in processes.values() for item in items}
            children = list(self.children.values())
            for process_group in groups:
                if _group_has_live_processes(process_group):
                    if not self._group_is_safe(process_group):
                        raise ControlError(409, "Nightlight process group changed while stopping")
                    try:
                        os.killpg(process_group, signal.SIGINT)
                    except ProcessLookupError:
                        continue
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline and any(
                _group_has_live_processes(group) for group in groups
            ):
                for child in children:
                    try:
                        child.wait(timeout=0.05)
                    except subprocess.TimeoutExpired:
                        pass
            for process_group in groups:
                if _group_has_live_processes(process_group):
                    if not self._group_is_safe(process_group):
                        raise ControlError(409, "Nightlight process group changed while stopping")
                    try:
                        os.killpg(process_group, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline and any(
                _group_has_live_processes(group) for group in groups
            ):
                time.sleep(0.05)
            for process_group in groups:
                if _group_has_live_processes(process_group):
                    if not self._group_is_safe(process_group):
                        raise ControlError(409, "Nightlight process group changed while stopping")
                    try:
                        os.killpg(process_group, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline and any(
                _group_has_live_processes(group) for group in groups
            ):
                time.sleep(0.05)
            if any(_group_has_live_processes(group) for group in groups):
                raise ControlError(500, "nightlight did not stop; check its private logs")
            for child in children:
                child.poll()
                self.children.pop(child.pid, None)
            for name in ("debug.jpg", "debug.jpg.tmp", "capture_reference"):
                path = NIGHTLIGHT_RAM_DIR / name
                if path.is_symlink():
                    raise ControlError(500, "Nightlight temporary file became unsafe")
                path.unlink(missing_ok=True)
            return self.status()


class ServiceManager:
    def __init__(self, settings: ControllerSettings):
        self.breath_vis = BreathVisProcess(settings)
        self.chronosnap = ChronoSnapService(settings.host)
        self.fast_timelapse = ComposeWebService(settings.host, "chronosnap-5s", FAST_TIMELAPSE_PORT, "/health", "ChronoSnap 5s")
        self.motioneye = ComposeWebService(settings.host, "motioneye", MOTIONEYE_PORT, "/", "motionEye")
        self.camera_viewer = ComposeWebService(settings.host, "camera-viewer", CAMERA_VIEWER_PORT, "/healthz", "Camera Viewer")
        self.nightlight: NightlightService | None = None
        self.nightlight_error: str | None = None
        try:
            self.nightlight = NightlightService(load_nightlight_settings(settings.host))
        except RuntimeError as exc:
            self.nightlight_error = str(exc)

    def _service_status(self, service: str) -> dict:
        if service == "breath-vis":
            return self.breath_vis.status()
        if service == "chronosnap-5s":
            return self.fast_timelapse.status()
        if service == "motioneye":
            return self.motioneye.status()
        if service == "chronosnap":
            return self.chronosnap.status()
        if service == "camera-viewer":
            return self.camera_viewer.status()
        if service == "nightlight":
            if self.nightlight is None:
                return {
                    "state": "unconfigured",
                    "health": "unavailable",
                    "can_start": False,
                    "can_stop": False,
                    "error": self.nightlight_error,
                }
            return self.nightlight.status()
        raise ControlError(404, "Unknown service")

    def status(self) -> dict:
        statuses = {}
        for service in ("chronosnap", "nightlight", "breath-vis", "camera-viewer", "motioneye", "chronosnap-5s"):
            try:
                statuses[service] = self._service_status(service)
            except ControlError as exc:
                statuses[service] = {
                    "state": "unknown",
                    "health": "unavailable",
                    "can_start": False,
                    "can_stop": False,
                    "error": str(exc),
                }
        return {"services": statuses}

    def action(self, service: str, action: str) -> dict:
        if action not in {"start", "stop"}:
            raise ControlError(404, "Unknown service action")
        if service == "breath-vis":
            return self.breath_vis.start() if action == "start" else self.breath_vis.stop()
        if service == "chronosnap-5s":
            return self.fast_timelapse.start() if action == "start" else self.fast_timelapse.stop()
        if service == "motioneye":
            return self.motioneye.start() if action == "start" else self.motioneye.stop()
        if service == "chronosnap":
            return self.chronosnap.start() if action == "start" else self.chronosnap.stop()
        if service == "camera-viewer":
            return self.camera_viewer.start() if action == "start" else self.camera_viewer.stop()
        if service == "nightlight":
            if self.nightlight is None:
                raise ControlError(503, self.nightlight_error or "nightlight is not configured")
            return self.nightlight.start() if action == "start" else self.nightlight.stop()
        raise ControlError(404, "Unknown service")


def make_handler(manager: ServiceManager, host: str):
    allowed_origin = f"http://{host}"
    expected_host = f"{host}:{CONTROL_PORT}"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, _format: str, *args: object) -> None:
            return

        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Vary", "Origin")
            if self.headers.get("Origin") == allowed_origin:
                self.send_header("Access-Control-Allow-Origin", allowed_origin)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _request_is_allowed(self, *, require_origin: bool) -> bool:
            if self.headers.get("Host", "").lower() != expected_host.lower():
                return False
            origin = self.headers.get("Origin")
            if require_origin:
                return origin == allowed_origin
            return origin in (None, allowed_origin)

        def do_OPTIONS(self) -> None:
            if not self._request_is_allowed(require_origin=True):
                self._send_json(403, {"error": "Origin not allowed"})
                return
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", allowed_origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Max-Age", "300")
            self.send_header("Vary", "Origin")
            self.end_headers()

        def do_GET(self) -> None:
            if not self._request_is_allowed(require_origin=False):
                self._send_json(403, {"error": "Request host or origin not allowed"})
                return
            path = urlsplit(self.path).path
            if path not in {"/api/services/status", "/api/breath-vis/status"}:
                self._send_json(404, {"error": "Not found"})
                return
            try:
                result = manager.status() if path == "/api/services/status" else manager.breath_vis.status()
                self._send_json(200, result)
            except ControlError as exc:
                self._send_json(exc.status, {"error": str(exc)})

        def do_POST(self) -> None:
            if not self._request_is_allowed(require_origin=True):
                self._send_json(403, {"error": "Origin not allowed"})
                return
            if (
                self.headers.get("Content-Length", "0") != "0"
                or "Transfer-Encoding" in self.headers
            ):
                self._send_json(400, {"error": "Request body is not accepted"})
                return
            path = urlsplit(self.path).path
            try:
                if path in {"/api/breath-vis/start", "/api/breath-vis/stop"}:
                    result = manager.action("breath-vis", path.rpartition("/")[2])
                else:
                    parts = path.strip("/").split("/")
                    if len(parts) != 4 or parts[:2] != ["api", "services"]:
                        self._send_json(404, {"error": "Not found"})
                        return
                    result = manager.action(parts[2], parts[3])
                self._send_json(200, result)
            except ControlError as exc:
                self._send_json(exc.status, {"error": str(exc)})

    return Handler


def main() -> None:
    settings = load_settings()
    manager = ServiceManager(settings)
    server = ThreadingHTTPServer(
        (settings.host, CONTROL_PORT),
        make_handler(manager, settings.host),
    )
    server.daemon_threads = True
    server.serve_forever()


if __name__ == "__main__":
    main()
