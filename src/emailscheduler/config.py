"""All environment-driven configuration. Importing this module validates required env vars and exits if any are missing."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

# src/emailscheduler/config.py → repo root is two parents up
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"


def env(name: str, default: str | None = None, *, required: bool = False) -> str:
    val = os.environ.get(name, default)
    if required and not val:
        sys.exit(f"Missing required env var: {name}")
    return val or ""


# Zoho IMAP
ZOHO_EMAIL = env("ZOHO_EMAIL", required=True)
ZOHO_APP_PASSWORD = env("ZOHO_APP_PASSWORD", required=True)
ZOHO_IMAP_HOST = env("ZOHO_IMAP_HOST", "imap.zoho.com")
ZOHO_IMAP_PORT = int(env("ZOHO_IMAP_PORT", "993"))
ZOHO_FOLDER = env("ZOHO_FOLDER", "INBOX")

# Filter
ALLOWED_SENDER = env("ALLOWED_SENDER", required=True)
TRIGGER_SUBJECT = env("TRIGGER_SUBJECT", required=True)

# Anthropic
ANTHROPIC_MODEL = env("ANTHROPIC_MODEL", "claude-opus-4-7")

# Google Calendar
GOOGLE_CLIENT_ID = env("GOOGLE_CLIENT_ID", required=True)
GOOGLE_CLIENT_SECRET = env("GOOGLE_CLIENT_SECRET", required=True)
GOOGLE_REFRESH_TOKEN = env("GOOGLE_REFRESH_TOKEN", required=True)
GOOGLE_CALENDAR_ID = env("GOOGLE_CALENDAR_ID", required=True)

# Behavior
POLL_INTERVAL_SECONDS = int(env("POLL_INTERVAL_SECONDS", "300"))
STATE_FILE_PATH = Path(env("STATE_FILE_PATH", str(DATA_DIR / "state.json")))
LOCATIONS_FILE_PATH = Path(env("LOCATIONS_FILE_PATH", str(DATA_DIR / "locations.json")))
DEFAULT_TIMEZONE = env("DEFAULT_TIMEZONE", "America/Edmonton")
LOG_LEVEL = env("LOG_LEVEL", "INFO")

# Limits
MAX_TRACKED_UIDS = 10_000
EMAIL_BODY_CHAR_LIMIT = 20_000


def configure_logging() -> None:
    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
