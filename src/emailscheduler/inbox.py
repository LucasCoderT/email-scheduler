"""Zoho IMAP polling: fetch, dedupe by UID, hand off to Claude + Calendar."""

from __future__ import annotations

import json
import logging
from typing import Any

from imap_tools import AND, MailBox

from .claude import extract_events
from .config import (
    ALLOWED_SENDER,
    EMAIL_BODY_CHAR_LIMIT,
    TRIGGER_SUBJECT,
    ZOHO_APP_PASSWORD,
    ZOHO_EMAIL,
    ZOHO_FOLDER,
    ZOHO_IMAP_HOST,
    ZOHO_IMAP_PORT,
)
from .gcal import build_service as build_calendar_service, create_event
from .state import save_state

log = logging.getLogger(__name__)


def poll_once(state: dict[str, Any]) -> None:
    processed: set[str] = set(state.get("processed_uids", []))

    with MailBox(ZOHO_IMAP_HOST, port=ZOHO_IMAP_PORT).login(
        ZOHO_EMAIL, ZOHO_APP_PASSWORD, initial_folder=ZOHO_FOLDER
    ) as mailbox:
        criteria = AND(seen=False, from_=ALLOWED_SENDER, subject=TRIGGER_SUBJECT)
        messages = list(mailbox.fetch(criteria, mark_seen=False))

        if not messages:
            log.debug("No matching unread messages")
            return

        log.info("Found %d candidate message(s)", len(messages))
        calendar_service = None

        for msg in messages:
            uid = msg.uid
            if uid in processed:
                log.debug("Skipping already-processed UID %s", uid)
                continue

            log.info(
                "Processing UID=%s subject=%r from=%s", uid, msg.subject, msg.from_
            )

            try:
                events = extract_events(
                    email_subject=msg.subject or "",
                    email_date=msg.date_str or "",
                    email_body=(msg.text or msg.html or "")[:EMAIL_BODY_CHAR_LIMIT],
                )
                log.info("Extracted %d event(s): %s", len(events), json.dumps(events))

                if calendar_service is None:
                    calendar_service = build_calendar_service()

                created = _create_all(calendar_service, uid, events)
                if created == 0:
                    # Nothing landed on the calendar — safe to retry the whole
                    # message on the next poll, same as before.
                    raise RuntimeError("No calendar events could be created")
                if created < len(events):
                    # Some events landed. Re-processing the message would
                    # duplicate those, so mark it done and shout about the rest.
                    log.error(
                        "UID %s: only %d/%d event(s) created — marking processed "
                        "to avoid duplicates; the failed ones above need manual "
                        "entry",
                        uid,
                        created,
                        len(events),
                    )

                mailbox.flag([uid], "\\Seen", True)
                processed.add(uid)
                state["processed_uids"].append(uid)
                save_state(state)

            except Exception:
                log.exception("Failed to process UID %s — leaving unread to retry", uid)


def _create_all(calendar_service, uid: str, events: list[dict[str, Any]]) -> int:
    """Insert every event, logging per-event outcomes. Returns the success count."""
    total = len(events)
    created = 0
    for i, event in enumerate(events, 1):
        try:
            link = create_event(calendar_service, event)
        except Exception:
            log.exception(
                "UID %s: failed to create event %d/%d: %s",
                uid,
                i,
                total,
                json.dumps(event),
            )
            continue
        created += 1
        log.info(
            "UID %s: created event %d/%d %r → %s",
            uid,
            i,
            total,
            event.get("summary"),
            link,
        )
    return created
