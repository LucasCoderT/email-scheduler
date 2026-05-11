"""Google Calendar service + event insertion."""

from __future__ import annotations

import logging
from typing import Any

from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build as build_google_service

from .config import (
    DEFAULT_TIMEZONE,
    GOOGLE_CALENDAR_ID,
    GOOGLE_CLIENT_ID,
    GOOGLE_CLIENT_SECRET,
    GOOGLE_REFRESH_TOKEN,
)

log = logging.getLogger(__name__)

_SCOPES = ["https://www.googleapis.com/auth/calendar.events"]


def build_service():
    creds = Credentials(
        token=None,
        refresh_token=GOOGLE_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=GOOGLE_CLIENT_ID,
        client_secret=GOOGLE_CLIENT_SECRET,
        scopes=_SCOPES,
    )
    creds.refresh(GoogleRequest())
    return build_google_service(
        "calendar", "v3", credentials=creds, cache_discovery=False
    )


def build_event_body(event: dict[str, Any]) -> dict[str, Any]:
    tz = event.get("timezone") or DEFAULT_TIMEZONE
    body: dict[str, Any] = {
        "summary": event["summary"],
        "description": event.get("description") or "",
    }

    if event.get("all_day"):
        body["start"] = {"date": event["start_datetime"]}
        body["end"] = {"date": event["end_datetime"]}
    else:
        body["start"] = {"dateTime": event["start_datetime"], "timeZone": tz}
        body["end"] = {"dateTime": event["end_datetime"], "timeZone": tz}

    if event.get("location"):
        body["location"] = event["location"]

    attendees = [a for a in (event.get("attendees") or []) if a]
    if attendees:
        body["attendees"] = [{"email": a} for a in attendees]

    recurrence = [r for r in (event.get("recurrence") or []) if r]
    if recurrence:
        body["recurrence"] = recurrence

    return body


def create_event(service, event: dict[str, Any]) -> str:
    created = (
        service.events()
        .insert(
            calendarId=GOOGLE_CALENDAR_ID,
            body=build_event_body(event),
            sendUpdates="none",
        )
        .execute()
    )
    return created.get("htmlLink") or created.get("id") or "<no link>"
