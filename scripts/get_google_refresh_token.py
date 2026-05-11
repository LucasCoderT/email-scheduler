#!/usr/bin/env python3
"""One-time helper: mint a Google OAuth refresh token for the calendar API.

Run on a machine with a browser:

    python scripts/get_google_refresh_token.py

Requirements:
- Set up an OAuth client ID in the Google Cloud Console with the calendar.events
  scope and "Desktop app" application type. No need to set up a redirect URI.
- Set the client ID and secret in GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET env

A browser window will open to authorize
the calendar.events scope. The refresh token is printed at the end — copy it
into GOOGLE_REFRESH_TOKEN on the server.
"""
import sys

from google_auth_oauthlib.flow import InstalledAppFlow
import os

SCOPES = ["https://www.googleapis.com/auth/calendar.events"]


def main() -> None:
    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")

    if not client_id or not client_secret:
        sys.exit("client_id and client_secret are required")

    config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }
    }

    flow = InstalledAppFlow.from_client_config(config, SCOPES)
    # access_type=offline + prompt=consent ensures Google returns a refresh_token
    # even on re-auth — without prompt=consent a previously-authorized account
    # won't get one.
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")

    if not creds.refresh_token:
        sys.exit("No refresh token returned. Try revoking access and re-running.")

    print()
    print("=== SUCCESS ===")
    print(f"GOOGLE_CLIENT_ID={client_id}")
    print(f"GOOGLE_CLIENT_SECRET={client_secret}")
    print(f"GOOGLE_REFRESH_TOKEN={creds.refresh_token}")
    print()
    print("Add these (plus GOOGLE_CALENDAR_ID) to the server's environment.")


if __name__ == "__main__":
    main()
