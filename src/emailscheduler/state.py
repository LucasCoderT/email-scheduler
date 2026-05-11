"""Processed-message UID persistence. Atomic write via tmp-rename."""

from __future__ import annotations

import json
import logging
from typing import Any

from .config import MAX_TRACKED_UIDS, STATE_FILE_PATH

log = logging.getLogger(__name__)


def load_state() -> dict[str, Any]:
    if STATE_FILE_PATH.exists():
        try:
            return json.loads(STATE_FILE_PATH.read_text())
        except json.JSONDecodeError:
            log.warning("State file %s was malformed; starting fresh", STATE_FILE_PATH)
    return {"processed_uids": []}


def save_state(state: dict[str, Any]) -> None:
    state["processed_uids"] = state["processed_uids"][-MAX_TRACKED_UIDS:]
    STATE_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE_PATH.with_suffix(STATE_FILE_PATH.suffix + ".tmp")
    tmp.write_text(json.dumps(state))
    tmp.replace(STATE_FILE_PATH)
