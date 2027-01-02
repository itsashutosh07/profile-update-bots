# Setup

Do the steps in order. Steps 1 to 7 get the bot running. Step 8 adds the dashboard, and step 9 makes the bot run on time.

**You need:** a GitHub account, a Naukri account that logs in with an email and password, the Gmail account that receives Naukri's OTP emails, and a computer with Python 3.9 or newer.

**Contents:** [1. Copy the project](#1-copy-the-project) · [2. Create a Google key](#2-create-a-google-key) · [3. Create the Gmail token](#3-create-the-gmail-token) · [4. Save your secrets](#4-save-your-secrets) · [5. Check the setup](#5-check-the-setup) · [6. Do the first run](#6-do-the-first-run) · [7. Turn on the schedule](#7-turn-on-the-schedule) · [8. Set up the dashboard](#8-set-up-the-dashboard) · [9. Make it run on time](#9-make-it-run-on-time) · [Replace an expired token](#replace-an-expired-token) · [Later](#later)

> **Read this first.** Your copy will be public, which the free dashboard needs. Your passwords stay secret, but anyone signed in to GitHub can read the run logs. More in [SECURITY.md](../SECURITY.md).

---

## 1. Copy the project

1. On this project's GitHub page, click **Fork** at the top right.
2. Leave everything as it is and click **Create fork**.

You now have `https://github.com/YOUR-NAME/profile-update-bots`. Do every later step in **your** copy.

## 2. Create a Google key

This lets the bot read the OTP email. It gets read-only access to Gmail.

1. Open [Google's personal app page](https://console.cloud.google.com/auth/overview/personal). Sign in with **the Gmail account that receives Naukri's OTP emails**. No other account will work later.
2. For **Application type**, choose **Desktop app**.
3. Tick the box to accept the terms and click **Continue**.
4. A box shows your **Client ID** and **Client secret**. Copy both somewhere safe now. Google does not show the secret again.
5. Open the [Gmail API page](https://console.cloud.google.com/apis/library/gmail.googleapis.com). Check that the project name at the top is the one you just made (`personal-mode-app` unless you changed it), then click **Enable**.

<details>
<summary>The personal page does not work for you?</summary>

Use the longer route:

1. Create a project in the [Google Cloud console](https://console.cloud.google.com/projectcreate), and enable the [Gmail API](https://console.cloud.google.com/apis/library/gmail.googleapis.com) in it.
2. Open [Google Auth platform](https://console.cloud.google.com/auth/overview) and click **Get started**. Enter any app name and your email, choose **External**, and finish.
3. Open **Audience** and click **Publish app**. Without this, your token stops working after 7 days.
4. Open **Clients**, click **Create client**, choose **Desktop app**, and click **Create**. Copy the Client ID and Client secret.

In step 3 below, Google will warn that it has not verified the app. That is your own app, so click **Advanced**, then **Go to (your app name)**.
</details>

## 3. Create the Gmail token

On your computer, open a terminal. Replace `YOUR-NAME` and run these one at a time:

```bash
git clone https://github.com/YOUR-NAME/profile-update-bots.git
```

```bash
cd profile-update-bots
```

```bash
python3 -m pip install google-auth-oauthlib
```

```bash
python3 naukri/get_gmail_token.py
```

On Windows, type `py` instead of `python3`.

<details>
<summary>"externally-managed-environment" error?</summary>

Your system protects its own Python. Run these two, then the last command above again:

```bash
python3 -m venv venv && source venv/bin/activate
```

```bash
python3 -m pip install google-auth-oauthlib
```
</details>

1. Paste the **Client ID** and press Enter.
2. Paste the **Client secret** and press Enter. Nothing appears while you paste. That is normal.
3. Your browser opens. Choose the same Gmail account as in step 2 and allow access.
4. The terminal prints `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET` and `GMAIL_REFRESH_TOKEN`, each with its value below it. Keep the window open for the next step.

## 4. Save your secrets

In your copy on GitHub, open **Settings → Secrets and variables → Actions**. Click **New repository secret** and add these six, one at a time. The names must match exactly.

| Name | Value |
|---|---|
| `NAUKRI_EMAIL` | The email you log in to Naukri with |
| `NAUKRI_PASSWORD` | Your Naukri password |
| `NAUKRI_HEADLINE` | Your resume headline. The bot **replaces** the one on Naukri with this text, so copy it from your profile |
| `GMAIL_CLIENT_ID` | From step 3 |
| `GMAIL_CLIENT_SECRET` | From step 3 |
| `GMAIL_REFRESH_TOKEN` | From step 3 |

Then close the terminal window, because it still shows your token.

## 5. Check the setup

This tests your secrets and Gmail without touching Naukri.

1. Open the **Actions** tab. If GitHub asks, confirm that you want to enable workflows.
2. On the left, click **Check Setup**, then **Run workflow**, then the green **Run workflow** button.
3. Wait for the run to appear, click it, then click **check**.

Every line should say `[OK]`. A `[FIX]` line says what is wrong. Fix it and run the check again.

## 6. Do the first run

1. In **Actions**, click **Update Naukri Profile (Manual)**, then **Run workflow**, then the green button.
2. Click the run to follow it. It usually takes 1 to 5 minutes.
3. Click **update / update** and look for the **Mark profile updated** step. If it has a tick, it worked.
4. Open your Naukri profile and check that it says it was updated today.

If another step starting with **Mark as** has the tick, look it up in the [results table](../README.md#what-to-expect). Do not run it again and again: Naukri blocks you after about 4 logins in 24 hours.

## 7. Turn on the schedule

GitHub switches off scheduled jobs in every new copy. Turn on both:

1. In **Actions**, click **Naukri Scheduler**, then **Enable workflow**.
2. Click **Keep Schedule Alive**, then **Enable workflow**. It stops GitHub from switching the schedule off after 60 quiet days.

**The bot now runs by itself.** The first automatic run can take a day or more to appear, because GitHub starts scheduled jobs late or not at all. [Step 9](#9-make-it-run-on-time) is there to fix that.

## 8. Set up the dashboard

### Publish it

1. Open **Settings → Pages**.
2. Under **Build and deployment**, set **Source** to **GitHub Actions**.
3. In **Actions**, click **Deploy Dashboard to GitHub Pages**, then **Run workflow**, then the green button.

When the run finishes, your dashboard is at `https://YOUR-NAME.github.io/profile-update-bots/`. It finds your copy by itself, so there is nothing to edit.

### Turn on its switch (optional)

The switch pauses and resumes the bot from the dashboard. It needs a sign-in, so that only you can use it.

1. Open [GitHub's new token page](https://github.com/settings/personal-access-tokens/new). Enter any name, and choose when the token should expire.
2. Under **Repository access**, choose **Only select repositories** and pick your copy.
3. Under **Permissions**, add **Actions** from the repository permissions and set it to **Read and write**. Read-only is not enough. Nothing else is needed.
4. Click **Generate token** and copy it.
5. Add three more secrets, the same way as in step 4:

   | Name | Value |
   |---|---|
   | `DASHBOARD_USERNAME` | Any name you like |
   | `DASHBOARD_PASSWORD` | A random password of at least 14 characters that you use nowhere else |
   | `DASHBOARD_TOKEN` | The token you just copied |

6. Run **Deploy Dashboard to GitHub Pages** again.
7. Click the run, then **deploy**, then **Create the encrypted sign-in file**. It should say `The dashboard token is allowed to use the switch.`

Open your dashboard and click **Sign in**. Each sign-in allows one change, then the switch locks again.

> **Use a strong password.** The token is published in encrypted form, so anyone can download that file and try passwords on it. Let your password manager make one up.

## 9. Make it run on time

GitHub delays or drops most scheduled jobs. A free cron service can start the bot's scheduler instead. This guide uses [cron-job.org](https://cron-job.org), but any service that can send a POST request with headers works.

### Create a token for it

Follow points 1 to 4 of [Turn on its switch](#turn-on-its-switch-optional) to create a **second** token. Don't reuse the dashboard's, so that you can cancel one without breaking the other. Write down the day it expires.

### Create the cron job

1. Sign in to [cron-job.org](https://console.cron-job.org) and click **Create cronjob**.
2. Enter any title, and this **URL** with your GitHub name in it:

   ```
   https://api.github.com/repos/YOUR-NAME/profile-update-bots/actions/workflows/naukri-scheduler.yml/dispatches
   ```

3. Under **Execution schedule**, choose **Every 30 minutes**.
4. In the **Notifications** tab, turn on **execution of the cronjob fails**. You then get an email when the token stops working.
5. In the **Advanced** tab, add three headers. Keep the space after `Bearer`.

   | Key | Value |
   |---|---|
   | `Authorization` | `Bearer YOUR-TOKEN` |
   | `Accept` | `application/vnd.github+json` |
   | `Content-Type` | `application/json` |

6. Set **Request method** to **POST**, and enter this **Request body** with the day your token expires, as year-month-day:

   ```json
   {"ref": "main", "inputs": {"token_expires": "2027-03-31"}}
   ```

7. Click **Test run**. It should answer `204 No Content`. Then click **Create**.

In **Actions → Naukri Scheduler**, a run called **Outside timer, token expires ...** should appear within a minute. Its log says how many days the token has left, and shows a warning during the last 14.

> **Never share the "Raw request" tab** of a test run. It contains your token.

---

## Replace an expired token

There are two tokens, and each works without the other. Their names and end dates are on [GitHub's token page](https://github.com/settings/personal-access-tokens).

1. Click the token, then **Regenerate token**. Choose a new end date and copy the new token. The old one stops working straight away.
2. Put the new one where the old one was:

| Token | Where it goes |
|---|---|
| Outside timer | On cron-job.org, edit the job. In **Advanced**, replace the token after `Bearer ` in the `Authorization` header, **and** the `token_expires` date in the request body. In **Common**, check that **Enable job** is on, because the service turns a job off after too many failures. Then do a **Test run** and save |
| Dashboard | Update the `DASHBOARD_TOKEN` secret, then run **Deploy Dashboard to GitHub Pages** again |

## Later

| When | Do this |
|---|---|
| You want a different headline | Update the `NAUKRI_HEADLINE` secret |
| You changed your Naukri password | Update the `NAUKRI_PASSWORD` secret |
| You changed your Google password | Google cancels the token. Repeat step 3 and update `GMAIL_REFRESH_TOKEN` |
| You paused the bot for 6 months or more | Google cancels unused tokens. Do the same as above |
| A GitHub token expired, or is about to | [Replace it](#replace-an-expired-token). Meanwhile the bot keeps running, but misses most of its times if it was the outside timer's |
| You changed a `DASHBOARD_` secret | Run **Deploy Dashboard to GitHub Pages** again |
| You want to pause without the dashboard | In **Actions**, run **Toggle Naukri Bot Schedule** with the box unticked. Run it ticked to resume |
| You want the latest version | On your copy's main page, click **Sync fork**, then **Update branch** |
| You want to stop for good | Pause the bot, delete the cron job, both GitHub tokens and the secrets, and remove the app from [your Google account](https://myaccount.google.com/connections) |

Something not working? See [Troubleshooting](TROUBLESHOOTING.md).
