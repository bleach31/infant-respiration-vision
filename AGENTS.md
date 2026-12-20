# VS Code / Codex agent instructions

**Start with [HANDOFF.md](HANDOFF.md) and [docs/rtsp-oss-hub.md](docs/rtsp-oss-hub.md).** This repository is a public **RTSP OSS evaluation hub**, with infant respiration-like motion observation as its first use case.

## Core intent

**Do not reinvent the wheel.** Do not implement another RTSP server, frame decoder, EVM algorithm, timelapse engine, or Web UI before demonstrating an unmet requirement in existing OSS. Prefer configuring and evaluating upstream go2rtc, ChronoSnap, nightlight, breath-vis, and potentially Motion.

## Mandatory environment isolation and portability (acceptance gate)

**No host-environment pollution. Portability is not optional.** Every third-party service must run in an isolated Docker/Compose container or a clearly isolated project-specific Python `uv`/`venv`. For this workstream, **go2rtc and ChronoSnap use Docker Compose**; **nightlight and breath-vis use separate uv/venv environments**. An upstream executable installed directly on the host is not an acceptable default.

- Never perform host-global `pip install`, `sudo pip`, `pip --break-system-packages`, `npm -g`, add a global Python path, compile/install OSS into host system dirs, or alter existing system services. Do not invoke upstream's `sudo` installer, systemd auto-enablement, host networking, privileged containers, or host-level modifications as a shortcut.
- Use tagged/pinned Docker images (prefer digest-lock after verifying official images) and lock Python dependencies/versions. Prefer upstream images to building custom ones. Do not force Docker-only software into a venv or vice versa.
- Keep all application-specific config, mutable storage, logs, and captured media in **ignored project-local `data/` directories or explicitly documented volumes**, with bind mounts relative to the Compose file/repository. Never store secrets in committed manifests or put videos/images in public Git.
- **LAN access is explicitly authorized by the operator (2026-12-20):** the landing page and selected OSS Web UIs MAY listen on the specific trusted home-LAN interface. Do **not** enforce loopback-only access against this approval or insist on VS Code port forwarding. Keep WAN/public access forbidden. Bind published ports to a configurable `LAN_BIND_IP` in a gitignored local environment file, not `0.0.0.0` and not an IP hardcoded in tracked files. Keep inter-service Compose networking private, and expose only intended UI ports. `go2rtc` RTSP may remain loopback-only unless a LAN client needs it. Verify real interfaces, Docker port mappings, firewall/router and from another trusted LAN device. Avoid hardcoded home directories, usernames and absolute host paths; use `.env.example` and portable UID/GID/TZ settings. Verify relative mounts.
- Make setup reproducible: document prerequisites (Docker Engine/Compose v2, Python/uv where applicable), bootstrapping from a clean checkout, start/stop/status, tests, version pins, persistence and backup/restore. `docker compose down` must leave persistent media/config intact; `down -v` or cleanup that deletes data is forbidden unless separately authorized.
- Verify migration by explaining the clean-host reproduction sequence and checking that credentials live only in untracked local config. Confirm host state before and after: no globally installed packages, newly registered services, unexpected open network ports or modifications outside project scope.
- If Docker/Compose or an OS dependency is absent, **report the exact prerequisite** and seek approval before installing anything on the host. Do not silently switch to a global install.
- Do not mark the implementation complete until both functionality **and** isolation/portability checks pass. Report any unverified claim explicitly.

## Current workstream

- The go2rtc + ChronoSnap **optional PoC scaffold** is on main (introduced in PR #3). Short live go2rtc relay tests and ChronoSnap-container RTSP input have been verified on the current workstation; the ChronoSnap UI "Test URL", image capture, and timelapse generation have not. Treat the exact results in `docs/validation.md` as workstation-specific evidence, not proof of sustained operation.
- go2rtc offers named `tapo_main` (2880×1620) and `tapo_sub` (640×360); current direct camera RTSP probes for both streams have succeeded. go2rtc relay equivalence must be measured.
- Use `infra/rtsp-hub/compose.yaml`, `scripts/generate_go2rtc_config.py`, and `docs/rtsp-oss-hub.md` without reimplementing their functionality. First consumer to try: ChronoSnap.
- Continue nightlight/breath-vis as independent venv/uv tools; do not force them into Docker solely for integration.
- All work is conducted on Ubuntu in VS Code; **operate the terminal and files directly** when available, rather than asking the operator to copy/paste shell commands. Physical camera positioning, capturing empty crib references, and credential/OS permission needs may require the operator.

## Execution requirements

1. Inspect the actual workspace: `pwd`, `git status --short --branch`, recent commits and available Docker/Compose/ffprobe. Preserve local changes, existing `data/`, `vendor/`, configuration and media. Fetch/pull main only if it can be done safely; avoid `reset --hard` and `git clean`.
2. Run `python3 -m unittest discover -s tests -v`. Review `docs/rtsp-oss-hub.md` and validate compose configuration if Docker is already available.
3. Verify generated secret config exists or generate from the existing ignored `.env`. **Never output or commit credentials, local IPs, RTSP source URLs, infant/room images, or private logs.** Never overwrite preexisting config without explicit approval.
4. Start opt-in go2rtc and test `tapo_main`/`tapo_sub` with ffprobe; then ChronoSnap opt-in profile, test preview, and with permission capture/compile a small sample timelapse. Verify image resolution/quality, CPU/memory/disk, reconnection, and network exposure. Never claim a successful live test before running it.
5. Keep secrets and captures under ignored `data/`. API/WebRTC listeners remain off unless explicitly needed. **The operator permits trusted home-LAN publication of the portal and ChronoSnap/other selected Web UIs.** Serve the portal at `http://<LAN_BIND_IP>/` on port 80, and ensure links to currently running OSS work from another household device (not merely localhost). The existing portal and ChronoSnap ports may be adjusted. Do not expose to WAN, guest/untrusted LAN or all interfaces. Warn that unauthenticated ChronoSnap can be opened by other trusted-LAN clients; optional auth is appropriate but not an excuse to refuse requested LAN use. Ask before installing OS packages, starting privileged host services, systemd registration, or exporting sensitive data.
6. Log verified pass/fail/unknown, versions/SHAs, sanitized evidence and remaining issues in docs. Don't merge unrelated PRs or alter production services unless explicitly approved.

## Current operator-approved landing page requirement (2026-12-20)

- The user wants a **clear, polished, visually cool homepage at the host's home-LAN HTTP root** linking all *running* OSS tools. Show service name, purpose, launch link, and honest live availability/status; disabled or not-yet-running services must not appear as healthy. Include ChronoSnap and future nightlight/breath-vis/Motion when running.
- An agent working on this same host reported local portal and ChronoSnap as loopback-only on ports 8090/18088, and said LAN access was prohibited. **That prohibition is outdated. The user expressly overrode it.** Inspect the existing local implementation and modify it in place; do not blindly recreate the portal or discard local uncommitted changes.
- Keep the UI/landing page in an isolated Docker service (or existing isolated solution), with portable configs, no global host installs, no unnecessary Docker socket exposure. Confirm port 80 availability first, prefer reverse proxy for consistent paths/links only when justified by existing OSS support. The actual bind address is set in ignored local config.
- The user has authorized **LAN interface exposure, not recording actual infant footage or exposure on the public internet**. Protect all credentials and recordings.

## Health and safety

This is experimental visual observation, **not a medical apnea monitor, SIDS-prevention device, or safety alarm**. Lack of visual periodicity is not proof of apnea. Never test unsafe positioning or occlusion using an infant.
