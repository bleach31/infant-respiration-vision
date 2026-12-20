# VS Code / Codex agent instructions

**Start with [HANDOFF.md](HANDOFF.md) and [docs/rtsp-oss-hub.md](docs/rtsp-oss-hub.md).** This repository is a public **RTSP OSS evaluation hub**, with infant respiration-like motion observation as its first use case.

## Core intent

**Do not reinvent the wheel.** Do not implement another RTSP server, frame decoder, EVM algorithm, timelapse engine, or Web UI before demonstrating an unmet requirement in existing OSS. Prefer configuring and evaluating upstream go2rtc, ChronoSnap, nightlight, breath-vis, and potentially Motion.

## Current workstream

- The go2rtc + ChronoSnap **optional PoC scaffold** is on main (introduced in PR #3). **No live hub or timelapse validation has been performed by this ChatGPT session.** Treat documentation, compose, and config generation as setup only.
- go2rtc offers named `tapo_main` (2880×1620) and `tapo_sub` (640×360); current direct camera RTSP probes for both streams have succeeded. go2rtc relay equivalence must be measured.
- Use `infra/rtsp-hub/compose.yaml`, `scripts/generate_go2rtc_config.py`, and `docs/rtsp-oss-hub.md` without reimplementing their functionality. First consumer to try: ChronoSnap.
- Continue nightlight/breath-vis as independent venv/uv tools; do not force them into Docker solely for integration.
- All work is conducted on Ubuntu in VS Code; **operate the terminal and files directly** when available, rather than asking the operator to copy/paste shell commands. Physical camera positioning, capturing empty crib references, and credential/OS permission needs may require the operator.

## Execution requirements

1. Inspect the actual workspace: `pwd`, `git status --short --branch`, recent commits and available Docker/Compose/ffprobe. Preserve local changes, existing `data/`, `vendor/`, configuration and media. Fetch/pull main only if it can be done safely; avoid `reset --hard` and `git clean`.
2. Run `python3 -m unittest discover -s tests -v`. Review `docs/rtsp-oss-hub.md` and validate compose configuration if Docker is already available.
3. Verify generated secret config exists or generate from the existing ignored `.env`. **Never output or commit credentials, local IPs, RTSP source URLs, infant/room images, or private logs.** Never overwrite preexisting config without explicit approval.
4. Start opt-in go2rtc and test `tapo_main`/`tapo_sub` with ffprobe; then ChronoSnap opt-in profile, test preview, and with permission capture/compile a small sample timelapse. Verify image resolution/quality, CPU/memory/disk, reconnection, and network exposure. Never claim a successful live test before running it.
5. Keep secrets and all captures under ignored `data/`. API/WebRTC listeners stay off, 8554/18088 loopback-only; no WAN/LAN port opening. Ask before installing OS packages, starting privileged services, systemd registration, or exporting sensitive data.
6. Log verified pass/fail/unknown, versions/SHAs, sanitized evidence and remaining issues in docs. Don't merge unrelated PRs or alter production services unless explicitly approved.

## Health and safety

This is experimental visual observation, **not a medical apnea monitor, SIDS-prevention device, or safety alarm**. Lack of visual periodicity is not proof of apnea. Never test unsafe positioning or occlusion using an infant.
