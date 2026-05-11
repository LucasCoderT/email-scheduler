"""Known-location lookup. Loaded once via @cache, rendered into Claude's system prompt."""

from __future__ import annotations

import json
import logging
from functools import cache

from .config import LOCATIONS_FILE_PATH

log = logging.getLogger(__name__)


@cache
def load_locations() -> list[dict[str, str]]:
    if not LOCATIONS_FILE_PATH.exists():
        return []
    try:
        data = json.loads(LOCATIONS_FILE_PATH.read_text())
    except json.JSONDecodeError:
        log.warning("Locations file %s is malformed; ignoring", LOCATIONS_FILE_PATH)
        return []
    if not isinstance(data, list):
        log.warning("Locations file should be a JSON list; ignoring")
        return []
    out: list[dict[str, str]] = []
    for entry in data:
        if isinstance(entry, dict) and "name" in entry and "address" in entry:
            out.append({"name": str(entry["name"]), "address": str(entry["address"])})
    return out


def render_locations_block(locs: list[dict[str, str]]) -> str:
    if not locs:
        return ""
    lines = "\n".join(f"- {loc['name']}: {loc['address']}" for loc in locs)
    return (
        "\n\nKnown locations — when the email mentions any of these by name "
        "(or a partial/loose form of the name), set the calendar event's "
        "location to the FULL address listed here verbatim. Match leniently: "
        "partial names, dropped suffixes ('Skatepark', 'Park'), alternate "
        "capitalization, and common nicknames should all resolve.\n\n"
        f"{lines}"
    )
