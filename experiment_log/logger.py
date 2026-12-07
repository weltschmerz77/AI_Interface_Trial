"""
EXPERIMENTAL DATA AND INTERACTION LOGGING.
One JSON object per line (JSONL) in data/logs/<session_id>.jsonl.
Every record carries the session id and a UTC timestamp. Chat turns carry the
FULL configuration snapshot active at that moment.
Note: on hosted platforms (e.g. Streamlit Cloud) local files may be wiped; for a
real study, swap this class for one that writes to a database or cloud storage.
"""
from __future__ import annotations
import json, uuid
from datetime import datetime, timezone
from pathlib import Path
import streamlit as st

LOG_DIR = Path(__file__).resolve().parent.parent / "data" / "logs"


def new_session_id() -> str:
    return "S-" + uuid.uuid4().hex[:8]


def get_session_id() -> str:
    if "session_id" not in st.session_state:
        st.session_state["session_id"] = new_session_id()
    return st.session_state["session_id"]


def log_event(event_type: str, **fields):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    sid = get_session_id()
    record = {"timestamp": datetime.now(timezone.utc).isoformat(),
              "session_id": sid, "event": event_type, **fields}
    with open(LOG_DIR / f"{sid}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")