"""Claude integration via the Claude Agent SDK.

Routes through the local `claude` CLI.
The CLI must be installed and logged in (`claude login`)
as the same user that runs the daemon.
"""

import asyncio
import logging
from datetime import datetime
from functools import cache
from typing import Any
from zoneinfo import ZoneInfo

from claude_agent_sdk import (
    ClaudeAgentOptions,
    create_sdk_mcp_server,
    query,
    tool,
)

from .config import ANTHROPIC_MODEL, DEFAULT_TIMEZONE
from .locations import load_locations, render_locations_block

log = logging.getLogger(__name__)


_TOOL_NAME = "create_calendar_event"
_MCP_SERVER_NAME = "calendar"
# The Agent SDK exposes MCP tools to the model under this prefixed name.
_FULL_TOOL_NAME = f"mcp__{_MCP_SERVER_NAME}__{_TOOL_NAME}"
# Upper bound on agentic turns per email. See the comment at the call site.
_MAX_TURNS = 40

_TOOL_INPUT_SCHEMA: dict[str, Any] = {
    "summary": str,
    "description": str,
    "start_datetime": str,
    "end_datetime": str,
    "all_day": bool,
    "timezone": str,
    "location": str,
    "attendees": list[str],
    "recurrence": list[str],
}

_TOOL_DESCRIPTION = (
    "Create ONE Google Calendar event extracted from the user's email. Call "
    "this tool once per distinct event — an email listing several sessions on "
    "different dates needs one call per session. "
    "Pick a sensible duration when one isn't stated (15-30 min for a "
    "coffee/call, 60 min for a meeting, 90-120 min for a meal). "
    "Use 'YYYY-MM-DDTHH:MM:SS' (no offset) for timed events and "
    "'YYYY-MM-DD' for all-day events. Use empty string / empty array for "
    "fields that aren't present in the email. The 'attendees' array must "
    "contain ONLY valid email addresses (strings with '@'). Names without an "
    "email do not count — return an empty array if no email addresses appear. "
    "The 'recurrence' array holds RFC-5545 RRULE strings for repeating "
    "events (e.g. ['RRULE:FREQ=WEEKLY;BYDAY=MO;COUNT=4']); start_datetime "
    "is the FIRST occurrence. Empty array for one-shot events."
)


_BASE_SYSTEM_PROMPT = f"""You convert short email instructions into Google Calendar events.

Default timezone: {DEFAULT_TIMEZONE} (use this unless the email explicitly names another).

You MUST call the `{_TOOL_NAME}` tool once for EVERY distinct event in the
email — never fewer. An email may contain one event or many. Do not respond
with prose.

Multiple events in one email:
- If the email lists several separate sessions/dates (e.g. a series of
  single-day camps on scattered dates, a list of "Upcoming" entries, a
  schedule table), create a SEPARATE event for each one — one tool call each.
  Work through the whole email from top to bottom; do not stop after the
  first entry.
- Do NOT collapse a list of unrelated dates into one event or into an RRULE.
  Recurrence is only for a genuinely regular repeating pattern ("every
  Monday for 4 weeks"). Scattered one-off dates are separate events even if
  they share a title and location.
- Each event's title may carry its own qualifier if the email gives one
  (e.g. "Skateboarding Day Camp (PD Day)").

Guidelines:
- Resolve relative dates ("tomorrow", "next Friday", "in two weeks") against the
  current date/time provided in the user message.
- Pick a sensible duration when one isn't stated: lessons will often be 1 hour
- Keep the title short and useful — it shows up directly on their calendar.
- Put helpful context (attendees, agenda, links) in the description.
- If only a date is given with no time, set all_day=true and use 'YYYY-MM-DD'.

Recurring events (use the `recurrence` field, list of RFC-5545 RRULE strings):
- start_datetime / end_datetime describe the FIRST occurrence only — Google
  Calendar expands the rest from the RRULE.
- Day-of-week codes: MO, TU, WE, TH, FR, SA, SU.
- Common patterns:
  * "every Monday for 4 weeks"  → ["RRULE:FREQ=WEEKLY;BYDAY=MO;COUNT=4"]
  * "weekly" (open-ended)       → ["RRULE:FREQ=WEEKLY"]
  * "every other Tuesday"       → ["RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=TU"]
  * "MWF for a month"           → ["RRULE:FREQ=WEEKLY;BYDAY=MO,WE,FR;COUNT=12"]
  * "daily for 5 days"          → ["RRULE:FREQ=DAILY;COUNT=5"]
  * "monthly on the 15th"       → ["RRULE:FREQ=MONTHLY;BYMONTHDAY=15"]
  * "until June 1"              → add ;UNTIL=YYYYMMDDTHHMMSSZ (UTC) to the rule
- Prefer COUNT over UNTIL when the email says "for N weeks/sessions" — it's
  easier to reason about and avoids timezone math.
- The summary/title applies to EVERY occurrence — don't put occurrence-
  specific text like "week 1 of 4" in it. Put the series length in the
  description if it's worth keeping.
- Leave `recurrence` empty ([]) for one-shot events.

Domain-specific phrasing (lesson scheduling):
- "N week lesson(s)" / "N week class" / "N week course" means N TOTAL
  occurrences, one per recurrence interval — not "lessons spanning N weeks".
  Always set COUNT=N. Examples:
  * "4 week lessons … Mondays"             → COUNT=4 (4 Mondays)
  * "2 week lessons … bi-weekly Thursdays" → COUNT=2 (2 Thursdays, 2 weeks apart)
  * "6 week class … MWF"                   → COUNT=18 (6 weeks × 3 days/week)"""


@cache
def system_prompt() -> str:
    return _BASE_SYSTEM_PROMPT + render_locations_block(load_locations())


async def _extract_async(user_content: str) -> list[dict[str, Any]]:
    # One entry per tool call. Claude calls the tool once per event, so an
    # email listing N sessions yields N dicts. Must NOT be merged into a single
    # dict — that was the original bug (every call overwrote the last).
    captured: list[dict[str, Any]] = []

    @tool(_TOOL_NAME, _TOOL_DESCRIPTION, _TOOL_INPUT_SCHEMA)
    async def _create_calendar_event(args: dict[str, Any]) -> dict[str, Any]:
        captured.append(dict(args))
        return {
            "content": [
                {
                    "type": "text",
                    "text": (
                        f"Event {len(captured)} captured. If the email contains "
                        "more events, keep going; otherwise you're done."
                    ),
                }
            ]
        }

    server = create_sdk_mcp_server(
        name=_MCP_SERVER_NAME,
        version="1.0.0",
        tools=[_create_calendar_event],
    )

    options = ClaudeAgentOptions(
        model=ANTHROPIC_MODEL,
        mcp_servers={_MCP_SERVER_NAME: server},
        allowed_tools=[_FULL_TOOL_NAME],
        system_prompt=system_prompt(),
        # Safety cap against runaway loops. Claude may issue one tool call per
        # turn, so an email with N events can legitimately take N+1 turns
        # (N calls + a closing acknowledgment). Keep this well above any
        # realistic event count — a 5-turn cap silently truncated multi-event
        # emails. The SDK raises if the cap is hit mid-flight; we tolerate
        # that as long as at least one event was captured.
        max_turns=_MAX_TURNS,
    )

    try:
        async for _ in query(prompt=user_content, options=options):
            pass
    except Exception as e:
        if not captured:
            raise
        log.warning(
            "Stream ended with %s after %d event(s) captured — proceeding with "
            "what we have; the email may contain more",
            e,
            len(captured),
        )

    if not captured:
        raise RuntimeError(f"Claude did not call the {_TOOL_NAME} tool")

    return captured


def extract_events(
    *,
    email_subject: str,
    email_date: str,
    email_body: str,
) -> list[dict[str, Any]]:
    """Return one event dict per distinct event found in the email (>= 1)."""
    now = datetime.now(ZoneInfo(DEFAULT_TIMEZONE))
    user_content = (
        f"Current date/time: {now.isoformat()} ({DEFAULT_TIMEZONE})\n\n"
        f"Email subject: {email_subject}\n"
        f"Email received: {email_date}\n\n"
        f"--- Email body ---\n{email_body}\n--- end body ---"
    )
    return asyncio.run(_extract_async(user_content))
