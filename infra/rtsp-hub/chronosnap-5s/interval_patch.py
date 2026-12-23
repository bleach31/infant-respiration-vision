"""Narrow downstream delta for the pinned ChronoSnap v3.9.1 image."""
from pathlib import Path


def replace_once(name: str, before: str, after: str) -> None:
    path = Path("/app") / name
    content = path.read_text()
    if content.count(before) != 1:
        raise SystemExit(f"Unexpected upstream content: {name}: {before!r}")
    path.write_text(content.replace(before, after))


for default in ("...", "None"):
    replace_once("backend/models.py", f"interval_seconds: {'int' if default == '...' else 'Optional[int]'} = Field({default}, ge=10",
                 f"interval_seconds: {'int' if default == '...' else 'Optional[int]'} = Field({default}, ge=5")
replace_once("frontend/index.html", 'id="interval_seconds" class="form-control" min="10" value="60"',
             'id="interval_seconds" class="form-control" min="5" value="5"')
replace_once("frontend/static/js/app.js", 'value="${job.interval_seconds}" min="10"',
             'value="${job.interval_seconds}" min="5"')
replace_once("frontend/static/js/app.js", "if (!interval || interval < 10)", "if (!interval || interval < 5)")
replace_once("frontend/static/js/app.js", "Interval must be at least 10 seconds", "Interval must be at least 5 seconds")
replace_once("backend/services/capture_scheduler.py", "runs every 10 seconds", "checks once per second")
replace_once("backend/services/capture_scheduler.py", "# Sleep for 10 seconds before next check\n            time.sleep(10)",
             "# Poll the existing due-time queue; do not change its scheduling rules.\n            time.sleep(1)")
