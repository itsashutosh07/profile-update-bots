#!/usr/bin/env python3
"""
Check the settings and the Gmail connection without logging in to Naukri.

Run it from GitHub (Actions > Check Setup) or on your computer with naukri/.env filled in.
Prints no secret values, because GitHub logs of a public repository are public.
"""
import os
import sys

from dotenv import load_dotenv

REQUIRED = (
    "NAUKRI_EMAIL",
    "NAUKRI_PASSWORD",
    "NAUKRI_HEADLINE",
    "GMAIL_CLIENT_ID",
    "GMAIL_CLIENT_SECRET",
    "GMAIL_REFRESH_TOKEN",
)
GMAIL_FIXES = (
    ("invalid_client", "GMAIL_CLIENT_ID or GMAIL_CLIENT_SECRET is wrong."),
    ("invalid_grant", "The refresh token has expired or was revoked. Create a new one: docs/SETUP.md, step 3."),
    ("has not been used in project", "The Gmail API is not enabled. See docs/SETUP.md, step 2."),
    ("accessNotConfigured", "The Gmail API is not enabled. See docs/SETUP.md, step 2."),
)


def report(ok, text):
    print(f"[{'OK' if ok else 'FIX'}] {text}")
    return ok


def check_gmail():
    from gmail_otp_reader import GmailOTPReader

    try:
        gmail = GmailOTPReader().service
        found = gmail.users().messages().list(userId="me", q="from:naukri.com", maxResults=1).execute()
    except Exception as e:
        unknown = f"{type(e).__name__}. See docs/TROUBLESHOOTING.md."
        fix = next((fix for sign, fix in GMAIL_FIXES if sign in str(e)), unknown)
        return report(False, f"Could not read Gmail. {fix}")
    report(True, "Gmail can be read")
    if not found.get("messages"):
        print("[NOTE] This Gmail has no emails from naukri.com. Is it the address your Naukri account uses?")
    return True


def main():
    load_dotenv()
    results = []
    for name in REQUIRED:
        is_set = bool(os.environ.get(name, "").strip())
        results.append(report(is_set, f"{name} is {'set' if is_set else 'missing'}"))
    if all(results[3:]):  # the three Gmail settings
        results.append(check_gmail())
    if all(results):
        print("\nEverything is ready. Next: run \"Update Naukri Profile (Manual)\".")
        return 0
    print("\nFix the lines marked [FIX], then run this check again.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
