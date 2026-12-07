"""CONVERSATION HISTORY: stores messages only. No config, no logging, no model code."""
from __future__ import annotations
from datetime import datetime, timezone
import streamlit as st

_KEY = "messages"


class ConversationHistory:
    def __init__(self):
        st.session_state.setdefault(_KEY, [])

    @property
    def messages(self):
        return st.session_state[_KEY]

    def add(self, role: str, content: str, meta: dict | None = None):
        self.messages.append({
            "role": role, "content": content, "meta": meta or {},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def as_api_messages(self):
        """Only role + content: what a model API expects."""
        return [{"role": m["role"], "content": m["content"]} for m in self.messages]

    def turn_count(self):
        return sum(1 for m in self.messages if m["role"] == "user")

    def clear(self):
        st.session_state[_KEY] = []