#!/usr/bin/env python3
"""Interactive dry-run: paste an email, see the extracted event + the
Google Calendar API body that would be POSTed. Nothing is sent anywhere.

Usage:
    python scripts/dry_run.py

Each iteration prompts for a subject (single line) and a body (multi-line,
terminated by a line containing only a single period `.`). Empty subject or
Ctrl-C / Ctrl-D quits.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Load .env if present (so the user doesn't have to source it).
try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except ImportError:
    pass

# Stub the env vars that aren't actually used by this script — extract_events
# only needs the Claude side, but config.py validates Zoho/Google up front.
for k, v in {
    "ZOHO_EMAIL": "dryrun@local",
    "ZOHO_APP_PASSWORD": "stub",
    "ALLOWED_SENDER": "stub",
    "TRIGGER_SUBJECT": "stub",
    "GOOGLE_CLIENT_ID": "stub",
    "GOOGLE_CLIENT_SECRET": "stub",
    "GOOGLE_REFRESH_TOKEN": "stub",
    "GOOGLE_CALENDAR_ID": "stub",
}.items():
    os.environ.setdefault(k, v)

from emailscheduler.claude import extract_events  # noqa: E402
from emailscheduler.gcal import build_event_body  # noqa: E402


BODY_SENTINEL = "."


def read_body() -> str:
    print(f"  Body (end with a single '{BODY_SENTINEL}' on its own line):")
    lines: list[str] = []
    while True:
        try:
            line = input("  > ")
        except EOFError:
            break
        if line.strip() == BODY_SENTINEL:
            break
        lines.append(line)
    return "\n".join(lines)


def run_one(n: int) -> bool:
    print(f"\n--- Email #{n} ---")

    body = read_body()
    if not body.strip():
        print("  (empty body — skipping)")
        return True

    print("\n  Calling Claude…")
    try:
        events = extract_events(
            email_subject="",
            email_date="",
            email_body=body,
        )
    except Exception as e:
        print(f"  ERROR: {e}")
        return True

    print(f"\n  Claude extracted {len(events)} event(s).")
    for i, event in enumerate(events, 1):
        print(f"\n  === Event {i}/{len(events)}: extracted (Claude tool input) ===")
        print(_indent(json.dumps(event, indent=2), 2))

        print(
            f"\n  === Event {i}/{len(events)}: Google Calendar API body (would be POSTed) ==="
        )
        print(_indent(json.dumps(build_event_body(event), indent=2), 2))

    return True


def _indent(text: str, n: int) -> str:
    pad = " " * n
    return "\n".join(pad + line for line in text.splitlines())


def main() -> None:
    print("emailscheduler dry-run. Ctrl-C any time to quit.")
    n = 0
    try:
        while True:
            n += 1
            if not run_one(n):
                break
    except KeyboardInterrupt:
        print()
    print("\nDone.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        sys.exit(f"fatal: {e}")
