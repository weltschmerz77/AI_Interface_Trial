"""CONVERSATION HISTORY (the chat currently open): messages only. No config, logging or model code."""
from __future__ import annotations
from datetime import datetime, timezone
import streamlit as st

_KEY = "messages"
_START = "context_start"     # index of the first message still sent to the model


def format_timestamp(iso: str) -> str:
    """'2026-12-08T05:32:05+00:00' -> '08 Dec 2026, 14:32:05 JST' (server's local time zone)."""
    return datetime.fromisoformat(iso).astimezone().strftime("%d %b %Y, %H:%M:%S %Z")


class ConversationHistory:
    def __init__(self):
        st.session_state.setdefault(_KEY, [])

    @property
    def messages(self):
        return st.session_state[_KEY]

    def load(self, messages: list):
        """Replace the conversation (used when opening a chat)."""
        st.session_state[_KEY] = messages
        st.session_state[_START] = 0

    def add(self, role: str, content: str, meta: dict | None = None) -> dict:
        """Adds a message (with its own timestamp) and returns it."""
        message = {"role": role, "content": content, "meta": meta or {},
                   "timestamp": datetime.now(timezone.utc).isoformat()}
        self.messages.append(message)
        return message

    def as_api_messages(self, max_chars: int | None = None):
        """role + content only, as a model API expects.

        With max_chars, only the most recent messages are sent. When the limit is hit, the
        window jumps forward to ~60% of the limit instead of sliding by one message each
        turn. A stable start lets Ollama reuse its cached reading of the conversation, so
        replies stay fast; a sliding start would force it to re-read everything every turn."""
        msgs = [{"role": m["role"], "content": m["content"]} for m in self.messages]
        if max_chars is None or not msgs:
            return msgs
        last = len(msgs) - 1
        start = min(st.session_state.get(_START, 0), last)
        size = lambda i: sum(len(m["content"]) for m in msgs[i:])
        if size(start) > max_chars:
            target = int(max_chars * 0.6)
            while start < last and size(start) > target:
                start += 1
            while start < last and msgs[start]["role"] != "user":   # begin on a user turn
                start += 1
            st.session_state[_START] = start
        return msgs[start:]

    def last_user_message(self):
        for m in reversed(self.messages):
            if m["role"] == "user":
                return m["content"]
        return None

    def remove_last_exchange(self):
        """Remove the latest user message and any AI reply after it (used for revisions)."""
        while self.messages and self.messages[-1]["role"] == "assistant":
            self.messages.pop()
        if self.messages and self.messages[-1]["role"] == "user":
            self.messages.pop()

    def clear(self):
        self.load([])
