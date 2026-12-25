"""
Start the scheduled Naukri update at the target times.

GitHub starts cron runs 1-10 hours late, and the delay changes from month to month,
so fixed cron times drift. Instead a check runs every 30 minutes: it waits when a
target is close, catches up when one was missed, retries once when the OTP email was
late, and otherwise does nothing.
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from login_limit import IST, api_get

TARGETS_IST = ("05:00", "08:30", "11:00", "14:00", "17:00")
LOOK_AHEAD = timedelta(minutes=55)
CATCH_UP = timedelta(hours=3)
WORKFLOW = "actions/workflows/update-naukri-scheduled.yml"


def nearest_targets(now):
    """Return the latest target at or before now, and the next one after it."""
    today = now.astimezone(IST).replace(second=0, microsecond=0)
    times = []
    for day in (-1, 0, 1):
        for target in TARGETS_IST:
            hour, minute = map(int, target.split(":"))
            times.append((today + timedelta(days=day)).replace(hour=hour, minute=minute))
    return max(t for t in times if t <= now), min(t for t in times if t > now)


def is_active():
    return api_get(WORKFLOW)["state"] == "active"


def runs_since(target):
    runs = api_get(f"{WORKFLOW}/runs?per_page=5")["workflow_runs"]
    return [r for r in runs if datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")) >= target]


def otp_was_late(run):
    if run["status"] != "completed":
        return False
    jobs = api_get(f"actions/runs/{run['id']}/jobs")["jobs"]
    return any(
        step["name"] == "Mark as OTP late" and step["conclusion"] == "success"
        for job in jobs
        for step in job["steps"]
    )


def reason_to_start(now, target):
    """Why a run should start right now for the latest target, or None."""
    if now - target >= CATCH_UP:
        return None
    runs = runs_since(target)
    if not runs:
        return "has not started yet"
    if len(runs) == 1 and otp_was_late(runs[0]):
        return "got its OTP email too late"
    return None


def dispatch():
    request = urllib.request.Request(
        f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/{WORKFLOW}/dispatches",
        data=json.dumps({"ref": "main"}).encode(),
        headers={
            "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
            "Accept": "application/vnd.github+json",
        },
        method="POST",
    )
    urllib.request.urlopen(request, timeout=20).close()
    time.sleep(15)  # let the new run appear before a queued check looks for it


def main():
    now = datetime.now(timezone.utc)
    previous, following = nearest_targets(now)
    print(f"[SCHEDULE] Now {now.astimezone(IST):%d %b %H:%M} IST, next target {following:%d %b %H:%M}")
    if not is_active():
        print("[SCHEDULE] Scheduled updates are paused")
        return

    reason = reason_to_start(now, previous)
    if reason:
        print(f"[SCHEDULE] The {previous:%H:%M} run {reason} - starting one now")
        dispatch()
    elif following - now <= LOOK_AHEAD:
        print(f"[SCHEDULE] Waiting for {following:%H:%M}", flush=True)
        time.sleep((following - now).total_seconds())
        if not is_active():
            print("[SCHEDULE] Scheduled updates were paused while waiting")
            return
        print(f"[SCHEDULE] Starting the {following:%H:%M} run")
        dispatch()
    else:
        print("[SCHEDULE] Nothing due")


if __name__ == "__main__":
    main()
