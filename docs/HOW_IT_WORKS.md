# How it works

For anyone who wants to understand or change the code. To install the bot, see [Setup](SETUP.md).

## The path of one run

```
naukri-scheduler.yml            GitHub starts it when it can (asked for every 30 minutes)
  └─ naukri/scheduler.py        Is a run due? Is the bot paused?
       └─ update-naukri-scheduled.yml
            └─ naukri-profile-update-reusable.yml
                 ├─ login_limit.py    Fewer than 4 logins in the last 24 hours?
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
| `login_limit.py` | Holds back a run that would be the 5th login in 24 hours |
| `scheduler.py` | The target times, and catching up on missed ones |
| `check_setup.py`, `get_gmail_token.py` | Used once, during setup |
| `tests/` | See [Tests](#tests) |

**`.github/workflows/`**

| Workflow | Started by | Job |
|---|---|---|
| Naukri Scheduler | Schedule | Starts the bot when a run is due |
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

GitHub does not start scheduled jobs on time. Its documentation says they can be delayed or dropped when it is busy. Between August and December 2026 the delay ranged from 1 to 10 hours. So the bot asks for a check every 30 minutes instead of at fixed times, and each check:

- waits, if a target time is less than 55 minutes away
- starts a run straight away, if the last target time was missed
- retries once, if the last run's OTP email came late
- otherwise does nothing

GitHub drops most of these checks too. From 26 to 29 December 2026 it started 3 to 5 a day instead of 48, which gave 2 or 3 updates a day. For exact times, something outside GitHub has to start **Naukri Scheduler**, for example a cron service calling GitHub's [workflow dispatch API](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event).

## The login limit

In 112 runs from November and December 2026, no login was refused with up to 3 logins in the previous 24 hours. With 4 or more, 27 of 34 were. So `login_limit.py` allows 4 in any 24 hours. It counts only the runs of the two update workflows, and its `[LIMIT]` log lines show the time of every login it counted. If a login frees up within the hour the run waits for it, otherwise it ends as **Rate limited**. This is a measurement, not a published rule, and Naukri can change it.

## The dashboard sign-in

GitHub Pages has no server to check a password. Instead, the deploy encrypts a GitHub token with your username and password and publishes only the result. Signing in decrypts it in your browser, where it stays in memory for one change or 10 minutes.

The key comes from the password (PBKDF2, 1,000,000 rounds) and needs both ML-KEM-1024 and a classic secret. The token itself is encrypted with AES-256-GCM. None of this helps if the password is easy to guess: see [SECURITY.md](../SECURITY.md).

## Run it on your computer

You need Chrome. This uses a real login, which counts towards the limit of 4.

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

`test_bot.py` runs the real bot against a fake Naukri site, once for each way a run can end. `test_schedule.py` tests the target times and the login limit with a fake clock.

## Common changes

| To change | Edit |
|---|---|
| The times | `TARGETS_IST` in `naukri/scheduler.py`. More than 5 a day is pointless because of the login limit |
| The login limit | `MAX_LOGINS` in `naukri/login_limit.py` |
| How long to wait for the OTP | `EMAIL_WAIT_SECONDS` in `naukri/otp.py` |
| A result, or a new one | `naukri/results.py`, the "Mark ..." steps in the reusable workflow, and `RESULTS` in `dashboard/index.html`. All three must match |
| The dashboard's colours | `:root` at the top of `dashboard/index.html` |
