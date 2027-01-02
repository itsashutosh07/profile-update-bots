# Naukri Profile Bot

Keeps your [Naukri.com](https://www.naukri.com) profile looking recently updated. It logs in a few times a day and saves your resume headline again, so you don't have to.

It runs for free on GitHub Actions, reads the login OTP from your Gmail by itself, and comes with a dashboard for your phone and computer.

**[See a live dashboard](https://itsashutosh07.github.io/profile-update-bots/)** · **[Set up your own](docs/SETUP.md)**

![The dashboard on a computer](docs/images/dashboard-desktop.png)

## What it does

1. Opens Naukri in a real Chrome browser on GitHub's servers and logs in with your email and password.
2. Waits for Naukri's OTP email, reads the code through the Gmail API, and enters it.
3. Opens your profile, saves your resume headline again, and checks that Naukri accepted it.
4. Records how the run ended. The dashboard shows it.

The headline text stays the same unless you change it. Nothing else on your profile is touched.

## Set up your own

Follow **[docs/SETUP.md](docs/SETUP.md)**. You need:

- a GitHub account (free)
- a Naukri account that logs in with an email and password
- the Gmail account that receives Naukri's OTP emails
- a computer with Python 3.9 or newer, used once

No server, credit card or coding is needed.

## What to expect

- **About 4 updates a day** with the free [outside timer](docs/SETUP.md#9-make-it-run-on-time). The bot tries at 5:00 AM, 8:30 AM, 11:00 AM, 2:00 PM and 5:00 PM IST. Without that timer, expect only 1 or 2, because GitHub starts scheduled jobs late or not at all.
- **You can pause and resume at any time.** If you resume within an hour of a missed time, the bot makes up that update. Otherwise it waits for the next time.
- **About one refused login a day** when all 5 runs start. Naukri usually refuses the 5th login within 24 hours. The bot tries anyway, but you can [make it skip that run](docs/HOW_IT_WORKS.md#the-login-limit).
- **Some runs won't update your profile,** for example when Naukri shows a CAPTCHA. The bot tries again at the next time by itself.

| Result | What happened | What to do |
|---|---|---|
| Updated | Your headline was saved | Nothing |
| Rate limited | Naukri said too many OTPs were requested, or the bot was set to skip the run | Nothing, the next run tries again |
| CAPTCHA | Naukri asked for a CAPTCHA | Nothing. If it repeats for days, log in to Naukri once yourself |
| Login refused | Naukri rejected a correct login | Nothing, the next run tries again |
| OTP late | No OTP email within 4 minutes | Nothing, the bot retries once |
| **Failed** | Something the bot does not recognise | Check [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) |

## Documentation

| Guide | What it covers |
|---|---|
| [Setup](docs/SETUP.md) | From nothing to a running bot, step by step, and how to replace an expired token |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Error messages and their fixes |
| [How it works](docs/HOW_IT_WORKS.md) | Files, workflows, schedule, tests, and how to change things |
| [Security and privacy](SECURITY.md) | What is secret, what is public, and what to do if something leaks |

## Before you use it

Naukri does not offer or approve this bot. Automated logins may go against its terms, and it could restrict your account. Use it only for your own profile, and at your own risk.

This project is not connected to Naukri.com or Info Edge.

## License

[MIT](LICENSE)
