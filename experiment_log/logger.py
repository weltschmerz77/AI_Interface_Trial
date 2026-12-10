"""
EXPERIMENTAL DATA AND INTERACTION LOGGING  (one file per participant).

Every participant has their own file:  data/participants/<PARTICIPANT_ID>.jsonl
One JSON object per line; records are only ever appended. Every record has:
  timestamp        UTC time the event was written (ISO 8601: date, year and time)
  timestamp_local  the same moment in the server's local time zone (with UTC offset)
  participant_id, chat_id (which chat was open), event, plus event-specific fields.

The same file is how a returning participant's chats are restored: read_participant_file()
replays the records. So never edit these files by hand.
Note: on hosted platforms local files may be wiped; back up data/participants/.
"""
from __future__ import annotations
import json
import secrets
from datetime import datetime, timezone
from pathlib import Path
import streamlit as st

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "participants"
LEGACY_CHAT_ID = "chat-1"     # records written before chats existed belong to this chat

_META_KEYS = ("preset", "preset_modified", "config", "system_prompt", "model", "backend",
              "latency_s", "first_token_s", "ollama_stats", "messages_sent", "history_truncated",
              "choices_shown", "choices_error", "choices_latency_s")
_CHAT_EVENTS = ("user_message", "assistant_response", "choices_generated", "choices_declined")


def get_participant_id():
    return st.session_state.get("participant_id")


def new_chat_id() -> str:
    return "c" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S") + secrets.token_hex(2)


def chat_title(text: str, n: int = 40) -> str:
    text = " ".join((text or "").split())
    if not text:
        return "New chat"
    return text[:n].rstrip() + ("…" if len(text) > n else "")


def _path(pid: str) -> Path:
    return DATA_DIR / f"{pid}.jsonl"


def log_event(event_type: str, **fields):
    pid = get_participant_id()
    if pid is None:
        raise RuntimeError("log_event called before a participant logged in")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    record = {"timestamp": now.isoformat(),
              "timestamp_local": now.astimezone().isoformat(),
              "participant_id": pid, "chat_id": st.session_state.get("chat_id"),
              "event": event_type, **fields}
    with open(_path(pid), "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


def read_participant_file(pid: str) -> dict:
    """Replay a participant's log. Returns:
       stats  running totals across all chats (queries, revisions, visits)
       chats  {chat_id: {"messages": [...], "choices": waiting options or None,
                         "title": str, "last_time": ISO time}}
    Revised exchanges are replaced by their revision, as on screen."""
    stats = {"queries": 0, "revisions": 0, "visits": 0}
    chats = {}
    path = _path(pid)
    if path.exists():
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                event = rec.get("event")
                if event == "participant_login":
                    stats["visits"] += 1
                    continue
                if event not in _CHAT_EVENTS:
                    continue
                chat = chats.setdefault(rec.get("chat_id") or LEGACY_CHAT_ID,
                                        {"messages": [], "choices": None, "title": "", "last_time": None})
                chat["last_time"] = rec["timestamp"]
                msgs = chat["messages"]
                stamp = rec.get("message_timestamp") or rec["timestamp"]
                if event == "user_message":
                    stats["queries"] += 1
                    if rec.get("is_revision"):
                        stats["revisions"] += 1
                        while msgs and msgs[-1]["role"] == "assistant":
                            msgs.pop()
                        if msgs and msgs[-1]["role"] == "user":
                            msgs.pop()
                    msgs.append({"role": "user", "content": rec.get("content", ""),
                                 "timestamp": stamp, "meta": {}})
                    chat["choices"] = None
                elif event == "assistant_response":
                    msgs.append({"role": "assistant", "content": rec.get("content", ""),
                                 "timestamp": stamp, "meta": {k: rec.get(k) for k in _META_KEYS}})
                    options = rec.get("choices_shown") or []       # older logs kept choices here
                    chat["choices"] = ({"options": options, "query_number": rec.get("query_number")}
                                       if options else None)
                elif event == "choices_generated":
                    options = rec.get("choices_shown") or []
                    chat["choices"] = ({"options": options, "query_number": rec.get("query_number")}
                                       if options else None)
                    if msgs and msgs[-1]["role"] == "assistant":
                        msgs[-1]["meta"].update(choices_shown=options, choices_error=rec.get("choices_error"),
                                                choices_latency_s=rec.get("choices_latency_s"))
                elif event == "choices_declined":
                    chat["choices"] = None
    for chat in chats.values():
        msgs = chat["messages"]
        if not msgs or msgs[-1]["role"] != "assistant":
            chat["choices"] = None
        chat["title"] = chat_title(next((m["content"] for m in msgs if m["role"] == "user"), ""))
    return {"stats": stats, "chats": chats}
