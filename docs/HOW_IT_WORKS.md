# How it works

For anyone who wants to understand or change the code. To install the bot, see [Setup](SETUP.md).

## The path of one run

```
outside timer (cron service)    Every 30 minutes, through GitHub's API
GitHub's own schedule           The backup: also every 30 minutes, but mostly late or dropped
  └─ naukri-scheduler.yml
       ├─ outside_timer.py      Logs how long the timer's token lasts. Never stops a run
       └─ scheduler.py          Is a run due? Is the bot paused?
       └─ update-naukri-scheduled.yml
            └─ naukri-profile-update-reusable.yml
                 ├─ login_limit.py    Counts recent logins, and may wait up to an hour
                 ├─ update.py         Log in, read the OTP, save the headline
                 └─ "Mark ..." step   Records the result

dashboard/index.html            Reads which "Mark ..." step ran, through GitHub's public API
  └─ switch                     Starts toggle-naukri-bot.yml, which pauses or resumes the schedule
```

## Files

**`naukri/`**

| File | Job |
|---|---|
| `update.py` | Runs everything and records the result |
| `login.py`, `otp.py`, `captcha.py` | Log in, enter the OTP, recognise CAPTCHAs |
| `gmail_otp_reader.py` | Finds the OTP email |
| `headline.py` | Saves the headline and checks that Naukri confirms it |
| `browser.py` | Starts Chrome |
| `results.py` | Every way a run can end |
| `login_limit.py` | Counts the logins of the last 24 hours. Waits, or skips the run if you turn that on |
| `scheduler.py` | The target times, and making up a missed one |
| `outside_timer.py` | Warns before the outside timer's token expires, and when the timer goes silent |
| `check_setup.py`, `get_gmail_token.py` | Used once, during setup |
| `tests/` | See [Tests](#tests) |

**`.github/workflows/`**

| Workflow | Started by | Job |
|---|---|---|
| Naukri Scheduler | The outside timer, or GitHub's schedule | Starts the bot when a run is due |
| Update Naukri Profile (Scheduled) | Naukri Scheduler | An automatic run. Disabled while the bot is paused |
| Update Naukri Profile (Manual) | You | A run right now. Works while paused |
| Naukri Profile Update (reusable) | The two above | The actual steps |
| Toggle Naukri Bot Schedule | You or the dashboard | Pauses or resumes, and records it in `config/naukri-bot.json` |
| Deploy Dashboard to GitHub Pages | Changes to the dashboard, or you | Publishes the dashboard and its encrypted sign-in file |
| Keep Schedule Alive | Weekly | Adds an empty commit after 30 quiet days, so GitHub keeps the schedule on |
| Check Setup | You | Tests the secrets and Gmail |

**`dashboard/`** is one page, `index.html`, with no build step. `ml-kem.js` and `login-crypto.js` handle the sign-in. `tools/create-login.js` creates the encrypted sign-in file during the deploy.

## The schedule

The target times are in `TARGETS_IST` in `naukri/scheduler.py`:

```python
TARGETS_IST = ("05:00", "08:30", "11:00", "14:00", "17:00")
```

GitHub does not start scheduled jobs on time. Its documentation says they can be delayed or dropped when it is busy. Between August and December 2026 the delay ranged from 1 to 10 hours. So the bot is checked every 30 minutes instead of at fixed times, and each check:

- waits, if a target time is less than 55 minutes away
- starts a run straight away, if a target time was missed in the last hour
- retries once within that hour, if the run's OTP email came late
- otherwise does nothing

An older missed time is skipped, for example after you resume a paused bot. Its login would count towards [the login limit](#the-login-limit) and could cost the next day an update. The limit is `MAKE_UP` in `scheduler.py`: one hour, plus 5 minutes because checks start a little late.

GitHub drops most of its own checks too. From 26 to 29 December 2026 it started 3 to 5 a day instead of 48, which gave 2 or 3 updates a day even though missed times were then made up hours later. With the one-hour limit, such checks alone would give about 1 or 2 (an estimate). So a cron service outside GitHub starts **Naukri Scheduler** through the [workflow dispatch API](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event), and GitHub's schedule stays on as the backup. To set it up, see [Setup, step 9](SETUP.md#9-make-it-run-on-time). Both can run together: a check never starts a second run for the same target time, except the one retry after a late OTP.

### The outside timer's token

The cron service needs a GitHub token, and tokens expire. GitHub does not tell a workflow which token started it, so the service sends the end date along as `token_expires`. The workflow puts it in the run's title, and `outside_timer.py` logs one `[TIMER]` line per check:

| Started by | What it logs |
|---|---|
| The outside timer | The end date and the days left. A warning during the last 14 days |
| GitHub's schedule | When the outside timer last rang. A warning if that was over 2 hours ago, saying whether the token has expired |
| You, by hand | That it was started by hand |

Warnings also appear on the run's page. An expired token cannot start a run, so only GitHub's late backup checks can report it. The cron service's own failure email usually comes first.

## The login limit

In 112 runs from November and December 2026, no login was refused with up to 3 logins in the previous 24 hours. With 4 or more, 27 of 34 were. So after 4 logins in 24 hours, `login_limit.py` waits if one frees up within the hour. Otherwise the run goes ahead, and Naukri will probably refuse it. It counts only the runs of the two update workflows, and its `[LIMIT]` log lines show the time of every login it counted. This is a measurement, not a published rule, and Naukri can change it.

To skip such runs instead, set `SKIP_AT_LIMIT = True` in `naukri/login_limit.py`. They then end as **Rate limited** without contacting Naukri.

## The dashboard sign-in

GitHub Pages has no server to check a password. Instead, the deploy encrypts a GitHub token with your username and password and publishes only the result. Signing in decrypts it in your browser, where it stays in memory for one change or 10 minutes.

The key comes from the password (PBKDF2, 1,000,000 rounds) and needs both ML-KEM-1024 and a classic secret. The token itself is encrypted with AES-256-GCM. None of this helps if the password is easy to guess: see [SECURITY.md](../SECURITY.md).

## Run it on your computer

You need Chrome. This uses a real login, which counts towards [the login limit](#the-login-limit).

```bash
python3 -m pip install -r naukri/requirements.txt
```

```bash
cp naukri/.env.example naukri/.env
```

Fill in `naukri/.env`, check it, then run the bot:

```bash
python3 naukri/check_setup.py
```

```bash
python3 naukri/update.py
```

Screenshots are saved in `Logs Screenshot/`.

To see the dashboard:

```bash
python3 -m http.server 8000 --directory dashboard
```

Open `http://localhost:8000`. It shows the repository named at the top of the script in `dashboard/index.html`.

## Tests

Neither uses Naukri or Gmail. The first needs Chrome and takes about a minute.

```bash
python3 naukri/tests/test_bot.py
```

```bash
python3 naukri/tests/test_schedule.py
```

`test_bot.py` runs the real bot against a fake Naukri site, once for each way a run can end. `test_schedule.py` tests the target times, the login limit and the outside timer's warnings with a fake clock.

## Common changes

| To change | Edit |
|---|---|
| The times | `TARGETS_IST` in `naukri/scheduler.py`. More than 5 a day is pointless because of the login limit |
| The login limit | `MAX_LOGINS` and `SKIP_AT_LIMIT` in `naukri/login_limit.py` |
| When to warn about the timer's token | `WARN_DAYS` and `SILENT_AFTER` in `naukri/outside_timer.py` |
| How long to wait for the OTP | `EMAIL_WAIT_SECONDS` in `naukri/otp.py` |
| A result, or a new one | `naukri/results.py`, the "Mark ..." steps in the reusable workflow, and `RESULTS` in `dashboard/index.html`. All three must match |
| The dashboard's colours | `:root` at the top of `dashboard/index.html` |
