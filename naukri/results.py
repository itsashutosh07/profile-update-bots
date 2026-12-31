"""
Every way a run can end. FAILED is reserved for problems we have not seen before,
so a red run always means "look at this one".

Adding a result: add it here, add its marker step to naukri-profile-update-reusable.yml,
and add it to RESULTS in dashboard/index.html.
"""
import json
import os
import re
from datetime import datetime

SUCCESS = "SUCCESS"                  # Headline saved
RATE_LIMITED = "RATE_LIMITED"        # Naukri says its OTP limit is reached, or login_limit.py skipped the run
CAPTCHA_BLOCKED = "CAPTCHA_BLOCKED"  # Naukri asked for a CAPTCHA; the next target tries again
LOGIN_REFUSED = "LOGIN_REFUSED"      # Naukri rejected a correct login ("Oops"); the next target tries again
OTP_LATE = "OTP_LATE"                # OTP email did not arrive in time; the scheduler retries once
FAILED = "FAILED"                    # Unknown problem; needs a person


class Result(Exception):
    """Raised anywhere in the bot to end the run with a known result."""

    def __init__(self, status, message, **details):
        super().__init__(message)
        self.status = status
        self.message = message
        self.details = details


def hide_personal(value):
    """GitHub logs of a public repository are public, so hide emails, phone numbers and codes."""
    text = re.sub(r"\S+@\S+", "<email>", str(value))
    return re.sub(r"\+?\d[\d\s-]{2,}\d", "<number>", text)


def write_result(folder, result):
    path = os.path.join(folder, "run_status.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "status": result.status,
                "message": result.message,
                "timestamp": datetime.now().isoformat(),
                "details": result.details,
            },
            f,
            indent=2,
        )
    print(f"[RESULT] {result.status}: {hide_personal(result.message)}")
    for key, value in result.details.items():
        print(f"[RESULT]   {key}: {hide_personal(value)}")
