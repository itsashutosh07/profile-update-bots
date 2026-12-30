# Security and privacy

## What stays secret

Your Naukri password, Gmail token and dashboard password are stored as GitHub Actions secrets. GitHub encrypts them, hides them in logs, and never shows them again, not even to you.

The Gmail access is read-only: the bot can read email but not send, change or delete it. The permission covers the whole mailbox, because Google offers no way to limit it to one sender. The code only searches for Naukri's OTP emails.

## What is public

If your copy is public, which the free dashboard needs:

| What | Who can see it | How long |
|---|---|---|
| The code, and when the bot ran | Everyone | Always |
| Run logs | Anyone signed in to GitHub | 90 days by default |
| The encrypted dashboard token | Everyone | Until the next deploy, or longer if someone saved it |

When a login goes wrong, the log also includes the first 300 characters of text from Naukri's page, with email addresses and long numbers hidden.

**Screenshots are off.** They show your phone number, email and salary, and anyone signed in to GitHub could download them. If you need them to fix a problem, add the repository variable `UPLOAD_SCREENSHOTS` with the value `true` under **Settings → Secrets and variables → Actions → Variables**. Remove it afterwards, and delete the screenshots from the run pages.

**To keep everything private,** make your copy private. The bot still works, but the dashboard doesn't, and scheduled checks then use up your account's free Actions allowance.

## The dashboard password

The encrypted token can be downloaded and attacked offline, with no limit on guesses. Its only real protection is a password that cannot be guessed. Use a random one of at least 14 characters that you use nowhere else. The deploy refuses shorter ones, but it cannot tell whether a long one is easy to guess.

While you are signed in, your browser sends the real token to GitHub. Anyone who copies it from there, for example from the browser's developer tools, can keep using it until it expires or you regenerate it. Signing out does not cancel it.

Someone who gets in could start, stop and cancel this repository's workflows, including turning the bot on or off. They could not read your secrets or change your code, as long as the token has only the **Actions** permission.

## The outside timer's token

If you use the [outside timer](docs/SETUP.md#9-make-it-run-on-time), the cron service stores a GitHub token that you cannot hide from it. Limit it to this one repository and the **Actions** permission, and give it an end date. Someone who gets it could then do the same as above, and delete run logs, but not read your secrets or change your code. The token's end date is public in the run titles. The token itself is not.

## If something leaks

| What | Do this |
|---|---|
| Dashboard password | Regenerate the token on [GitHub's token page](https://github.com/settings/personal-access-tokens), change `DASHBOARD_PASSWORD` and `DASHBOARD_TOKEN`, then run the deploy again. Changing only the password is not enough, because an old copy of the file still opens with the old one |
| Outside timer's token | [Replace it](docs/SETUP.md#replace-an-expired-token). The old one stops working straight away |
| Gmail token or client secret | Remove the app from [your Google account](https://myaccount.google.com/connections), then repeat steps 2 to 4 of the [setup](docs/SETUP.md) |
| Naukri password | Change it on Naukri, then update `NAUKRI_PASSWORD` |

Never commit `naukri/.env`. Git ignores it, but check before you push.

## Report a problem

Open an issue that says you found a security problem, without the details, and ask for a private way to share them.
