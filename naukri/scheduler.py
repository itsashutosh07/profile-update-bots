"""
Start the scheduled Naukri update at the target times.

A check is asked for every 30 minutes, by an outside timer and by GitHub's own schedule,
which delays or drops most of its runs. Each check waits when a target is close, makes up
one that was missed in the last hour, retries once when the OTP email was late, and otherwise
does nothing. An older missed target is skipped: its login would use up one of the next day's.
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timedelta, timezone

import outside_timer
from login_limit import IST, api_get

TARGETS_IST = ("05:00", "08:30", "11:00", "14:00", "17:00")
LOOK_AHEAD = timedelta(minutes=55)
MAKE_UP = timedelta(minutes=65)  # one hour, plus 5 minutes because checks start a little late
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


def reason_to_start(target, now):
    """Why a run should start right now for the latest target, or None."""
    runs = runs_since(target)
    if now - target > MAKE_UP:
        if not runs:
            print(f"[SCHEDULE] The {target:%H:%M} run was missed over an hour ago - skipping it")
        return None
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
    outside_timer.report(now)
    if not is_active():
        print("[SCHEDULE] Scheduled updates are paused")
        return

    reason = reason_to_start(previous, now)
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
