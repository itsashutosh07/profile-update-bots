#!/usr/bin/env python3
"""
Create the Gmail refresh token the bot uses to read OTP emails.

    pip install google-auth-oauthlib
    python3 naukri/get_gmail_token.py

Asks for your OAuth client ID and secret, opens the browser once, and prints the three
values to save as GitHub secrets. Nothing is written to disk. See docs/SETUP.md, step 3.
"""
from getpass import getpass

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def main():
    client_id = input("Client ID: ").strip()
    client_secret = getpass("Client secret (hidden while you paste): ").strip()
    if not client_id.endswith(".apps.googleusercontent.com") or not client_secret:
        raise SystemExit("The client ID should end in .apps.googleusercontent.com, and the secret cannot be empty.")

    flow = InstalledAppFlow.from_client_config(
        {
            "installed": {
                "client_id": client_id,
                "client_secret": client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": ["http://localhost"],
            }
        },
        SCOPES,
    )
    print("\nOpening your browser. Choose the Gmail account that receives Naukri's OTP emails.")
    credentials = flow.run_local_server(port=0, prompt="consent")

    print("\nSave these three as GitHub secrets, then clear this window. Do not share them.\n")
    print(f"GMAIL_CLIENT_ID\n{client_id}\n")
    print(f"GMAIL_CLIENT_SECRET\n{client_secret}\n")
    print(f"GMAIL_REFRESH_TOKEN\n{credentials.refresh_token}")


if __name__ == "__main__":
    main()
