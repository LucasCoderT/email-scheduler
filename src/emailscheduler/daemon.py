"""Main poll loop, signal handling, lifecycle."""

from __future__ import annotations

import logging
import signal
import time

from .config import (
    ALLOWED_SENDER,
    ANTHROPIC_MODEL,
    DEFAULT_TIMEZONE,
    POLL_INTERVAL_SECONDS,
    TRIGGER_SUBJECT,
    ZOHO_EMAIL,
    configure_logging,
)
from .inbox import poll_once
from .locations import load_locations
from .state import load_state

log = logging.getLogger(__name__)

_shutdown = False


def _handle_signal(signum, _frame):
    global _shutdown
    log.info("Received signal %s, shutting down after current poll", signum)
    _shutdown = True


def main() -> None:
    configure_logging()
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    log.info(
        "Starting emailscheduler: poll=%ds zoho=%s sender=%s subject=%r model=%s tz=%s locations=%d",
        POLL_INTERVAL_SECONDS,
        ZOHO_EMAIL,
        ALLOWED_SENDER,
        TRIGGER_SUBJECT,
        ANTHROPIC_MODEL,
        DEFAULT_TIMEZONE,
        len(load_locations()),
    )

    state = load_state()

    while not _shutdown:
        try:
            poll_once(state)
        except Exception:
            log.exception("Poll cycle failed")

        for _ in range(POLL_INTERVAL_SECONDS):
            if _shutdown:
                break
            time.sleep(1)

    log.info("Shutdown complete")
