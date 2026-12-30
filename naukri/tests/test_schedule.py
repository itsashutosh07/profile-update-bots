"""
Check the login limit and the scheduler with a fake clock and a fake GitHub API.

    python naukri/tests/test_schedule.py
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import login_limit
import scheduler

IST = login_limit.IST
SCHEDULED = "update-naukri-scheduled.yml"


def at(text):
    return datetime.strptime(f"2027 {text}", "%Y %d %b %H:%M").replace(tzinfo=IST)


class FakeWorld:
    """A clock that only moves when the code sleeps, and the runs GitHub would report."""

    def __init__(self, now, runs=(), active=(True,)):
        self.now, self.started, self.active = at(now), [], list(active)
        # runs: (time, marker step that ran)
        self.runs = [(at(t), marker) for t, marker in runs]
        world = self

        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return world.now.astimezone(tz)

        class Time:
            @staticmethod
            def sleep(seconds):
                assert seconds >= 0
                world.now += timedelta(seconds=seconds)

        for module in (login_limit, scheduler):
            module.datetime, module.time, module.api_get = Clock, Time, self.api
        scheduler.dispatch = lambda: self.started.append(f"{self.now.astimezone(IST):%H:%M}")

    def api(self, path):
        if path.endswith("/jobs"):
            time, marker = self.runs[int(path.split("/")[2])]
            stamp = time.astimezone(login_limit.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            return {"jobs": [{"steps": [{"name": marker, "conclusion": "success", "completed_at": stamp}]}]}
        if path.startswith("actions/runs?"):
            # The list shared by all workflows: the scheduler's own checks fill all 100 places
            return {"workflow_runs": [{"id": 0, "conclusion": "success", "path": "naukri-scheduler.yml"}] * 100}
        if "/runs" in path and SCHEDULED not in path:
            return {"workflow_runs": []}  # only scheduled updates ran
        if "/runs" in path:
            found = [
                {
                    "id": i,
                    "created_at": time.astimezone(login_limit.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "status": "in_progress" if marker is None else "completed",
                    "conclusion": None if marker is None else "success",
                }
                for i, (time, marker) in enumerate(self.runs)
            ]
            return {"workflow_runs": found[::-1]}
        return {"state": "active" if (self.active.pop(0) if len(self.active) > 1 else self.active[0]) else "disabled_manually"}


OK, LATE, CAPTCHA = "Mark profile updated", "Mark as OTP late", "Mark as CAPTCHA blocked"


class Scheduler(unittest.TestCase):
    def check(self, now, runs, expected, active=(True,)):
        world = FakeWorld(now, runs, active)
        with contextlib.redirect_stdout(io.StringIO()):
            scheduler.main()
        self.assertEqual(world.started, expected)

    def test_waits_for_a_close_target(self):
        self.check("05 Jan 13:20", [("05 Jan 11:00", OK)], ["14:00"])

    def test_waits_across_midnight_targets(self):
        self.check("05 Jan 04:20", [("04 Jan 17:00", OK)], ["05:00"])

    def test_nothing_due(self):
        self.check("05 Jan 12:30", [("05 Jan 11:00", OK)], [])

    def test_catches_up_a_missed_target(self):
        self.check("05 Jan 14:10", [("05 Jan 11:00", OK)], ["14:10"])

    def test_catches_up_even_hours_later(self):
        self.check("05 Jan 21:00", [("05 Jan 14:00", OK)], ["21:00"])
        self.check("06 Jan 02:00", [("05 Jan 21:00", OK)], [])

    def test_retries_a_late_otp_once(self):
        self.check("05 Jan 11:40", [("05 Jan 11:00", LATE)], ["11:40"])
        self.check("05 Jan 12:10", [("05 Jan 11:00", LATE), ("05 Jan 11:40", LATE)], [])

    def test_does_not_retry_captcha_or_a_running_update(self):
        self.check("05 Jan 11:40", [("05 Jan 11:00", CAPTCHA)], [])
        self.check("05 Jan 11:40", [("05 Jan 11:00", None)], [])

    def test_paused(self):
        self.check("05 Jan 14:10", [], [], (False,))
        self.check("05 Jan 13:20", [("05 Jan 11:00", OK)], [], (True, False))


class LoginLimit(unittest.TestCase):
    def check(self, now, logins, allowed, waited_minutes=0):
        world = FakeWorld(now, [(t, OK) for t in logins])
        start = world.now
        with tempfile.TemporaryDirectory() as folder:
            output, env = Path(folder, "out"), Path(folder, "env")
            output.touch(), env.touch()
            os.environ.update(GITHUB_OUTPUT=str(output), GITHUB_ENV=str(env))
            with contextlib.redirect_stdout(io.StringIO()):
                login_limit.main()
            self.assertEqual("allowed=false" not in output.read_text(), allowed)
            self.assertEqual("RATE_LIMITED" not in env.read_text(), allowed)
        self.assertEqual(round((world.now - start).total_seconds() / 60), waited_minutes)

    def test_three_logins_run_at_once(self):
        self.check("05 Jan 17:00", ["05 Jan 05:00", "05 Jan 08:30", "05 Jan 11:00"], True)

    def test_old_logins_do_not_count(self):
        self.check("05 Jan 17:00", ["04 Jan 16:00", "04 Jan 16:50", "05 Jan 05:00", "05 Jan 08:30", "05 Jan 11:00"], True)

    def test_waits_when_a_login_frees_up_soon(self):
        # 25 December 2026: run #11 came 9 minutes too early and got a CAPTCHA
        self.check("25 Dec 08:21", ["24 Dec 08:30", "24 Dec 17:42", "24 Dec 21:08", "24 Dec 23:00"], True, 9)

    def test_skips_when_the_wait_is_long(self):
        self.check("05 Jan 17:00", ["05 Jan 05:00", "05 Jan 08:30", "05 Jan 11:00", "05 Jan 14:00"], False)

    def test_scheduler_checks_cannot_hide_logins(self):
        FakeWorld("05 Jan 17:00", [(t, OK) for t in ("05 Jan 05:00", "05 Jan 08:30", "05 Jan 11:00", "05 Jan 14:00")])
        self.assertEqual(len(login_limit.recent_logins(login_limit.datetime.now(login_limit.timezone.utc))), 4)

    def test_runs_when_github_cannot_be_read(self):
        world = FakeWorld("05 Jan 17:00")
        login_limit.recent_logins, real = lambda now: 1 / 0, login_limit.recent_logins
        try:
            with contextlib.redirect_stdout(io.StringIO()) as log:
                login_limit.main()
        finally:
            login_limit.recent_logins = real
        self.assertIn("continuing", log.getvalue())


if __name__ == "__main__":
    unittest.main()
