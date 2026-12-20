# Agent instructions — Infant Respiration Vision

**Entry point for the next VS Code Codex session: read [HANDOFF.md](HANDOFF.md) first.** It contains the verified C236 stream facts, exact PR/branch status and task plan. Do not ask the operator to copy/paste shell commands that you can execute yourself.

## Purpose

This repository prototypes non-contact observation of infant **respiration-like surface motion** using a Tapo C236 camera. Posture and visibility are inputs to observation quality; history and notification are downstream. This is not a medical device, apnea alarm, or SIDS prevention system.

**Primary design rule: do not reinvent the wheel.** Evaluate existing OSS `adnanakil/nightlight` and `chrisirhc/breath-vis` as-is before adding recognition algorithms or a new dashboard. Read `docs/requirements.md`, `docs/design-principles.md` (on design PR #1 if not merged), and `docs/trial-nightlight-breath-vis.md`.

## Operator workflow

- The operator works in VS Code on an Ubuntu Linux PC and expects **the coding agent to run commands directly** in the VS Code workspace, not ask them to manually copy/paste shell commands.
- Check the current working directory and branch before editing. Work on the current feature branch or a new feature branch. Do not merge PRs without explicit authorization.
- Prefer concrete actions, tests, and concise factual results over instructions for the operator to perform work the agent can perform.
- Request user action only for physical tasks or GUI/credentials not accessible through the workspace, e.g. positioning the C236 or verifying its live picture.

## Current verified hardware facts (2026-12-20)

The user has already run `python3 scripts/probe_camera.py` successfully on both streams:

| RTSP stream | Video | FPS reported by ffprobe | Audio |
| --- | --- | --- | --- |
| stream1 | H.264 2880×1620 | 30/1 | pcm_alaw |
| stream2 | H.264 640×360 | 30/1 | pcm_alaw |

These are connection metadata checks, **not proof of stable 30fps or successful respiration detection**.

## Next execution steps (after agent gets local tool access)

1. Inspect the working tree, Python, ffprobe, available disk, project branch, and dependencies. Never print `.env`, RTSP URLs, camera credentials, or private video.
2. For `nightlight`: use the pinned upstream version and isolated `vendor/nightlight/.venv` as documented in `docs/trial-nightlight-breath-vis.md`; never use the upstream sudo installer/systemd at PoC stage. Generate ignored local config via `scripts/generate_nightlight_env.py`. Establish ROI with camera stationary and only capture **empty-crib** day and IR references with the operator's confirmation that the crib is empty.
3. Run `nightlight` tracker and dashboard, verify state, timestamps, error reasons, CPU load, and shutdown. Preserve meaningful logs without credentials. The dashboard may be bound to the approved private LAN address; it must not be exposed to the WAN or public networks.
4. Stop nightlight before `breath-vis` to avoid concurrent camera-session issues. Use pinned upstream `breath-vis` with isolated `uv` environment, start synthetic demo, then C236 stream2 and stream1 separately. Check ROI, background reference patch, waveform, quality diagnostics, and idle behavior.
5. Check empty-crib / synthetic negative controls and unstable-input cases before drawing conclusions. Do not perform hazardous tests with an infant. Report **observed vs inferred vs untested** separately.
6. Run repository tests, keep evaluation results in a design/PoC branch, and offer a Draft PR. Document commands and versions; redact private information.

## Security and environment

- Repo is **public**. Never commit, echo, paste into PRs, or upload `.env`, account details, internal IPs, credentials, actual room/baby images, video, or sensitive biometric observations.
- Do not copy sensitive configuration files or private IP addresses into public docs or commits. Upstream UIs have no authentication. They may bind to an operator-approved private LAN address; they must not be bound to public/WAN interfaces or port-forwarded externally.
- Do not run `sudo pip`, `pip --break-system-packages`, or modify system Python; use per-upstream virtual environments. Ask before installing system packages, starting services, forwarding public ports, or transmitting media off the local host.
- No medical or life-safety claims: absence of a periodic visual signal is not proof of apnea, and a periodic signal is not proof of adequate breathing.
