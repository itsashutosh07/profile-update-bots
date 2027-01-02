# Troubleshooting

Start with **Actions → Check Setup → Run workflow**. It finds most setup mistakes without using up a Naukri login.

## The bot

To see why a run ended the way it did, open it in **Actions**, click **update / update**, open **Run update script**, and look for the `[RESULT]` line near the end.

| What you see | Why | Fix |
|---|---|---|
| `Missing settings: ...` | A secret is missing or empty | Add the named secret: [Setup, step 4](SETUP.md#4-save-your-secrets) |
| `Could not read Gmail` with `invalid_grant` | The Gmail token expired or was cancelled | Repeat [step 3](SETUP.md#3-create-the-gmail-token) and update `GMAIL_REFRESH_TOKEN` |
| `Could not read Gmail` with `invalid_client` | Wrong client ID or secret | Check `GMAIL_CLIENT_ID` and `GMAIL_CLIENT_SECRET` |
| `Could not read Gmail` with `has not been used in project` | The Gmail API is off | [Step 2](SETUP.md#2-create-a-google-key), last point |
| Always **OTP late** | The OTP goes to another inbox, or as an SMS | The Gmail account must be the one Naukri writes to. The bot cannot read SMS |
| `neither an OTP form nor a CAPTCHA after the password` | Usually a wrong email or password | The same line shows the text that was on the page. Check `NAUKRI_EMAIL` and `NAUKRI_PASSWORD` |
| `could not save the headline` | Naukri probably changed its profile page | [Turn screenshots on](../SECURITY.md#what-is-public) for one run and look under **Artifacts** on its page |
| **Login refused** or **CAPTCHA** about once a day | Normal: Naukri usually refuses the 5th login within 24 hours | Nothing, or [skip that run](HOW_IT_WORKS.md#the-login-limit) |
| **Rate limited** | Naukri said too many OTPs were requested, or the bot was set to skip the run | Nothing |
| **CAPTCHA** or **Login refused** on every run for days | Naukri distrusts these logins | Pause the bot for a day and log in once yourself |

## The schedule

| What you see | Why | Fix |
|---|---|---|
| No automatic runs at all | The schedule is off in new copies | [Step 7](SETUP.md#7-turn-on-the-schedule) |
| Only 1 or 2 automatic runs a day | GitHub delays and drops scheduled jobs | Add the [outside timer](SETUP.md#9-make-it-run-on-time). If you have it, see the next section |
| `Scheduled updates are paused` in the scheduler's log | The bot is paused | Resume it from the dashboard, or run **Toggle Naukri Bot Schedule** with the box ticked |
| `The 17:00 run was missed over an hour ago - skipping it` | The bot was paused or no check came in time. Older missed runs are not made up | Nothing, the next time runs as usual |
| It stopped after about two months | GitHub switches off schedules after 60 quiet days | Enable **Naukri Scheduler** and **Keep Schedule Alive** again |

## The outside timer

Open the job's history on cron-job.org, or the newest **Naukri Scheduler** run in **Actions**, and look for the `[TIMER]` line.

| What you see | Why | Fix |
|---|---|---|
| `Token expires on ..., N day(s) left` | The token ends soon | [Replace it](SETUP.md#replace-an-expired-token) |
| `Token expired on ...`, or the cron service shows `401` | The token expired or was deleted | [Replace it](SETUP.md#replace-an-expired-token) |
| `The outside timer has been silent since ...` | The cron job is off or failing | Check the job's history and that it is enabled |
| `its token_expires date (...) has passed` or `not a date` | The date in the request body is wrong. The token itself works | Correct `token_expires` in the cron job |
| The cron service shows `403` | The token may not start workflows | Edit the token: your repository selected, **Actions** on **Read and write** |
| The cron service shows `404` | The address is wrong | Check your GitHub name and the repository name in the URL |
| The cron service shows `422` | The request body is wrong, or **Naukri Scheduler** is disabled | Compare the body with [step 9](SETUP.md#create-the-cron-job), and enable the workflow |

## The dashboard

| What you see | Why | Fix |
|---|---|---|
| Page not found (404) | Not published yet | [Step 8](SETUP.md#8-set-up-the-dashboard). Set the source to **GitHub Actions** before running the deploy |
| `Status unknown`, or `GitHub's free lookups are used up` | GitHub allows 60 lookups an hour per internet connection | Wait for the time shown, or sign in |
| No runs, but there are some in Actions | Your copy is private, or you use a custom domain | Make it public. For a custom domain, set `GITHUB_OWNER` and `GITHUB_REPO` in `dashboard/index.html` |
| Runs marked **Not checked** | The first visit saves lookups | Refresh once |
| `Sign-in is off because ...` | A `DASHBOARD_` secret is missing or too short | Fix what it names, then run the deploy again |
| `Wrong username or password` after changing a secret | The page still has the old login | Run **Deploy Dashboard to GitHub Pages** again |
| `GitHub refused the change` | The token cannot start workflows | Edit the token: your repository selected, **Actions** on **Read and write** |
| `The GitHub token behind this sign-in has expired` | The token's end date passed | [Replace it](SETUP.md#replace-an-expired-token) |
| Changes don't show up | Browsers keep the page for up to 10 minutes | Wait, then refresh |

## Gmail setup

| What you see | Fix |
|---|---|
| `client_user_mismatch` | You chose a different Google account from the one that made the key. Use the same one |
| `Access blocked` | On the longer route in step 2, publish the app first |
| The browser says it cannot connect after you allow access | Run the script again and leave the terminal open until the browser says it is done |
| Still stuck | Make a new key with [step 2](SETUP.md#2-create-a-google-key) and start again from there |

If none of this helps, open an issue with the `[RESULT]` line. Remove anything personal first.
