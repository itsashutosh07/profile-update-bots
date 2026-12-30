"""
Log how long the outside timer's GitHub token lasts, and notice when the timer goes silent.

The outside timer is a cron service that starts naukri-scheduler.yml through GitHub's API.
GitHub does not tell a workflow which token started it, so the timer sends the end date itself:

    {"ref": "main", "inputs": {"token_expires": "2027-03-31"}}

The workflow puts that date in the run's title. An expired token cannot start anything, so
checks started by GitHub's own schedule read the latest title and report the silence.
"""
import os
from datetime import date, datetime, timedelta

from login_limit import IST, api_get

TITLE = "Outside timer, token expires "  # must match run-name in naukri-scheduler.yml
RUNS = "actions/workflows/naukri-scheduler.yml/runs?event=workflow_dispatch&per_page=50"
WARN_DAYS = 14
SILENT_AFTER = timedelta(hours=2)
FIX = "See docs/SETUP.md, 'Replace an expired token'."


def log(text, warn=False):
    print(f"[TIMER] {text}")
    if warn:
        print(f"::warning title=Outside timer::{text}")  # shown on the run's page


def parse(text):
    try:
        return date.fromisoformat(text.strip())
    except ValueError:
        return None


def report_ring(text, today):
    """The timer started this check, so its token works right now."""
    expires = parse(text)
    if not expires:
        log("Token works, but token_expires is not a date like 2027-03-31. Correct it in the timer's request body.", warn=True)
        return
    days = (expires - today).days
    if days < 0:
        log(f"Token works, but its token_expires date ({expires:%d %b %Y}) has passed. Correct it in the timer's request body.", warn=True)
    elif days <= WARN_DAYS:
        log(f"Token expires on {expires:%d %b %Y}, {days} day(s) left. {FIX}", warn=True)
    else:
        log(f"Token works. It expires on {expires:%d %b %Y}, {days} days left")


def report_silence(now):
    """GitHub's schedule started this check. Is the outside timer still ringing?"""
    ring = next((r for r in api_get(RUNS)["workflow_runs"] if r["display_title"].startswith(TITLE)), None)
    if not ring:
        return  # no outside timer has been set up
    last = datetime.fromisoformat(ring["created_at"].replace("Z", "+00:00"))
    last_text = f"{last.astimezone(IST):%d %b %H:%M} IST"
    if now - last <= SILENT_AFTER:
        log(f"Outside timer last rang at {last_text}")
        return
    expires = parse(ring["display_title"][len(TITLE):])
    if expires and expires <= now.astimezone(IST).date():
        log(f"Token expired on {expires:%d %b %Y}. The outside timer has been silent since {last_text}. {FIX}", warn=True)
    else:
        log(f"The outside timer has been silent since {last_text}. Check its history at the cron service. See docs/TROUBLESHOOTING.md.", warn=True)


def report(now):
    """Only logs. A problem here must never stop the scheduler."""
    try:
        token_expires = os.environ.get("TOKEN_EXPIRES", "")
        if token_expires:
            report_ring(token_expires, now.astimezone(IST).date())
        elif os.environ.get("GITHUB_EVENT_NAME") == "schedule":
            report_silence(now)
        else:
            log("Started by hand, or by an outside timer that does not send token_expires")
    except Exception as e:
        log(f"Could not check the outside timer ({type(e).__name__}: {e}); continuing")
