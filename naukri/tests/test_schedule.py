"""
Check the login limit, the scheduler and the outside timer with a fake clock and a fake GitHub API.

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
import outside_timer
import scheduler

IST = login_limit.IST
SCHEDULED = "update-naukri-scheduled.yml"


def at(text):
    return datetime.strptime(f"2027 {text}", "%Y %d %b %H:%M").replace(tzinfo=IST)


class FakeWorld:
    """A clock that only moves when the code sleeps, and the runs GitHub would report."""

    def __init__(self, now, runs=(), active=(True,), rings=()):
        self.now, self.started, self.active = at(now), [], list(active)
        # runs: (time, marker step that ran)
        self.runs = [(at(t), marker) for t, marker in runs]
        # rings: (time, title) of scheduler runs started through the API, newest first
        self.rings = [(at(t), title) for t, title in rings]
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

        for module in (login_limit, outside_timer, scheduler):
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
        if "naukri-scheduler.yml/runs" in path:
            stamp = "%Y-%m-%dT%H:%M:%SZ"
            return {"workflow_runs": [
                {"created_at": time.astimezone(login_limit.timezone.utc).strftime(stamp), "display_title": title}
                for time, title in self.rings
            ]}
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

    def test_makes_up_a_missed_target_for_one_hour(self):
        # Switched on at 17:50: the next check starts just after 18:00
        self.check("05 Jan 18:01", [("05 Jan 14:00", OK)], ["18:01"])
        self.check("05 Jan 18:30", [("05 Jan 14:00", OK)], [])
        self.check("06 Jan 02:00", [("05 Jan 14:00", OK)], [])

    def test_an_old_missed_target_does_not_block_the_next_one(self):
        self.check("05 Jan 10:30", [("05 Jan 05:00", OK)], ["11:00"])
        self.check("06 Jan 04:30", [("05 Jan 14:00", OK)], ["05:00"])

    def test_retries_a_late_otp_once(self):
        self.check("05 Jan 11:40", [("05 Jan 11:00", LATE)], ["11:40"])
        self.check("05 Jan 12:00", [("05 Jan 11:00", LATE), ("05 Jan 11:40", LATE)], [])
        self.check("05 Jan 12:30", [("05 Jan 11:00", LATE)], [])

    def test_does_not_retry_captcha_or_a_running_update(self):
        self.check("05 Jan 11:40", [("05 Jan 11:00", CAPTCHA)], [])
        self.check("05 Jan 11:40", [("05 Jan 11:00", None)], [])

    def test_paused(self):
        self.check("05 Jan 14:10", [], [], (False,))
        self.check("05 Jan 13:20", [("05 Jan 11:00", OK)], [], (True, False))


class OutsideTimer(unittest.TestCase):
    RING = "Outside timer, token expires "

    def check(self, expected, warns, token_expires="", event="workflow_dispatch", rings=(), now="05 Jan 12:30"):
        world = FakeWorld(now, rings=rings)
        os.environ.update(TOKEN_EXPIRES=token_expires, GITHUB_EVENT_NAME=event)
        try:
            with contextlib.redirect_stdout(io.StringIO()) as log:
                outside_timer.report(world.now)
        finally:
            del os.environ["TOKEN_EXPIRES"], os.environ["GITHUB_EVENT_NAME"]
        self.assertIn(expected, log.getvalue())
        self.assertEqual("::warning" in log.getvalue(), warns)
        return log.getvalue()

    def test_shows_the_days_left(self):
        self.check("expires on 31 Mar 2027, 85 days left", False, "2027-03-31")
        self.check("20 Jan 2027, 15 days left", False, "2027-01-20")

    def test_warns_two_weeks_before_the_end(self):
        self.check("19 Jan 2027, 14 day(s) left", True, "2027-01-19")
        self.check("05 Jan 2027, 0 day(s) left", True, "2027-01-05")

    def test_wrong_dates_are_reported_and_not_printed(self):
        self.check("(04 Jan 2027) has passed", True, "2027-01-04")
        log = self.check("not a date", True, "::error::31/03/2027")
        self.assertNotIn("::error::", log)

    def test_backup_check_reports_an_expired_token(self):
        rings = [("05 Jan 03:00", "Naukri Scheduler"), ("04 Jan 23:30", self.RING + "2027-01-04")]
        self.check("Token expired on 04 Jan 2027. The outside timer has been silent since 04 Jan 23:30", True,
                   event="schedule", rings=rings)

    def test_backup_check_reports_silence_before_the_end(self):
        log = self.check("silent since 05 Jan 10:00", True, event="schedule",
                         rings=[("05 Jan 10:00", self.RING + "2027-03-31")])
        self.assertNotIn("Token expired", log)

    def test_backup_check_is_calm_when_all_is_well(self):
        self.check("last rang at 05 Jan 12:00", False, event="schedule", rings=[("05 Jan 12:00", self.RING + "2027-03-31")])
        self.assertEqual(self.check("", False, event="schedule"), "")  # no outside timer in use

    def test_a_problem_never_stops_the_scheduler(self):
        world = FakeWorld("05 Jan 14:10", [("05 Jan 11:00", OK)])
        outside_timer.api_get = lambda path: 1 / 0
        os.environ["GITHUB_EVENT_NAME"] = "schedule"
        try:
            with contextlib.redirect_stdout(io.StringIO()) as log:
                scheduler.main()
        finally:
            del os.environ["GITHUB_EVENT_NAME"]
        self.assertIn("continuing", log.getvalue())
        self.assertEqual(world.started, ["14:10"])

    def test_the_guide_it_points_to_exists(self):
        guide = Path(__file__).resolve().parents[2] / "docs/SETUP.md"
        self.assertIn("## Replace an expired token", guide.read_text())
        self.assertIn("Replace an expired token", outside_timer.FIX)

    def test_the_workflow_uses_the_title_this_code_looks_for(self):
        workflow = Path(__file__).resolve().parents[2] / ".github/workflows/naukri-scheduler.yml"
        self.assertIn(f"format('{outside_timer.TITLE}{{0}}'", workflow.read_text())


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

    def test_goes_ahead_when_the_wait_is_long(self):
        self.assertFalse(login_limit.SKIP_AT_LIMIT)
        self.check("05 Jan 17:00", ["05 Jan 05:00", "05 Jan 08:30", "05 Jan 11:00", "05 Jan 14:00"], True)

    def test_can_be_set_to_skip(self):
        login_limit.SKIP_AT_LIMIT = True
        try:
            self.check("05 Jan 17:00", ["05 Jan 05:00", "05 Jan 08:30", "05 Jan 11:00", "05 Jan 14:00"], False)
        finally:
            login_limit.SKIP_AT_LIMIT = False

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
