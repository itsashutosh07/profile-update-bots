"""
Hold back a run when another login would exceed Naukri's limit.

Naukri usually answers a 5th login within 24 hours with "Oops! something went wrong"
or a CAPTCHA (measurements: docs/HOW_IT_WORKS.md). So allow at most 4 per rolling
24 hours: wait if a login frees up within the hour, otherwise skip the run.

Runs before the bot in GitHub Actions, standard library only. If the GitHub API
cannot be read, the run is allowed.
"""
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

MAX_LOGINS = 4
WINDOW = timedelta(hours=24)
MAX_WAIT = timedelta(hours=1)
IST = timezone(timedelta(hours=5, minutes=30))
# Test: from 1 to 3 January 2027 no run is skipped, to see how Naukri answers a 5th login.
# Remove this and its use in main() afterwards.
TEST_START = datetime(2027, 1, 1, tzinfo=IST)
TEST_END = datetime(2027, 1, 4, tzinfo=IST)
WORKFLOWS = (
    "update-naukri-scheduled.yml",
    "update-profile.yml",
)


def api_get(path):
    request = urllib.request.Request(
        f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/{path}",
        headers={
            "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def recent_logins(now):
    """Times of successful profile updates in the window, oldest first."""
    # One extra hour covers runs that were created before the window but logged in inside it
    since = (now - WINDOW - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    # Ask per workflow: the scheduler's own checks could fill a shared list of 100
    query = f"runs?per_page=100&created={urllib.parse.quote('>=' + since)}"
    runs = [run for name in WORKFLOWS for run in api_get(f"actions/workflows/{name}/{query}")["workflow_runs"]]
    times = []
    for run in runs:
        if run["conclusion"] != "success":
            continue
        for job in api_get(f"actions/runs/{run['id']}/jobs")["jobs"]:
            for step in job["steps"]:
                if step["name"] == "Mark profile updated" and step["conclusion"] == "success":
                    done = datetime.fromisoformat(step["completed_at"].replace("Z", "+00:00"))
                    if done > now - WINDOW:
                        times.append(done)
    return sorted(times)


def main():
    while True:
        now = datetime.now(timezone.utc)
        try:
            logins = recent_logins(now)
        except Exception as e:
            print(f"[LIMIT] Could not read recent runs ({type(e).__name__}: {e}); continuing")
            return

        print(f"[LIMIT] Successful logins in the last 24h: {len(logins)} (limit {MAX_LOGINS})")
        for login in logins:
            print(f"[LIMIT]   {login.astimezone(IST):%d %b %H:%M} IST")
        if len(logins) < MAX_LOGINS:
            return

        free_at = logins[-MAX_LOGINS] + WINDOW
        free_at_text = f"{free_at.astimezone(IST):%d %b %H:%M} IST"
        if free_at - now > MAX_WAIT:
            if TEST_START <= now < TEST_END:
                print("[LIMIT] Limit reached, but going ahead: no run is skipped from 1 to 3 January 2027")
                return
            break
        print(f"[LIMIT] Waiting for the next free login at {free_at_text}", flush=True)
        time.sleep((free_at - now).total_seconds() + 5)

    print(f"[LIMIT] Skipping this run. Next login allowed from {free_at_text}")
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        f.write("allowed=false\n")
    with open(os.environ["GITHUB_ENV"], "a") as f:
        f.write("BOT_STATUS=RATE_LIMITED\n")


if __name__ == "__main__":
    main()
