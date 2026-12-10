"""FRONTEND: participant login (ID + password), logout, and restoring earlier chats."""
from __future__ import annotations
import time
import streamlit as st
from settings.participants import normalise_participant_id, authenticate, preset_for
from experiment_log.logger import read_participant_file, log_event, new_chat_id

_MAX_FAILURES = 5          # wrong passwords allowed ...
_LOCK_SECONDS = 300        # ... before that ID is locked for this long

_PER_PARTICIPANT_KEYS = ("participant_id", "query_count", "revision_count", "visit_number",
                         "last_query_time", "last_response_time", "choices", "revising",
                         "pending", "chat_id", "chat_index")


@st.cache_resource
def _failures():
    """Shared by all browser tabs: {participant_id: (failed_attempts, last_attempt_time)}."""
    return {}


def _is_locked(pid):
    count, last = _failures().get(pid, (0, 0.0))
    if count >= _MAX_FAILURES and time.time() - last < _LOCK_SECONDS:
        return True
    if count >= _MAX_FAILURES:
        _failures().pop(pid, None)
    return False


def _record_failure(pid):
    count, _ = _failures().get(pid, (0, 0.0))
    _failures()[pid] = (count + 1, time.time())


def start_participant(pid, cm, history, researcher_mode):
    ss = st.session_state
    data = read_participant_file(pid)
    stats, chats = data["stats"], data["chats"]
    ss["participant_id"] = pid
    ss["query_count"] = stats["queries"]          # counts continue across visits and chats
    ss["revision_count"] = stats["revisions"]
    ss["visit_number"] = stats["visits"] + 1
    ss["last_query_time"] = None
    ss["last_response_time"] = None
    ss["revising"] = False
    ss["pending"] = None
    ss["chat_index"] = {cid: {"title": c["title"], "last_time": c["last_time"]}
                        for cid, c in chats.items() if c["messages"]}
    if ss["chat_index"]:                          # reopen the most recent chat
        current = max(ss["chat_index"], key=lambda c: ss["chat_index"][c]["last_time"])
        history.load(chats[current]["messages"])
        ss["choices"] = chats[current]["choices"]
    else:                                         # first visit: an empty new chat
        current = new_chat_id()
        history.load([])
        ss["choices"] = None
    ss["chat_id"] = current
    if not researcher_mode:                       # participants get their assigned condition
        cm.apply_preset(preset_for(pid, cm.presets))
    log_event("participant_login", visit_number=ss["visit_number"],
              prior_queries=stats["queries"], prior_revisions=stats["revisions"],
              chats_available=len(ss["chat_index"]), restored_messages=len(history.messages),
              preset=cm.active_preset, researcher_mode=researcher_mode, config=cm.snapshot())


def end_participant(history):
    ss = st.session_state
    log_event("participant_logout", queries_total=ss.get("query_count"),
              revisions_total=ss.get("revision_count"))
    for key in _PER_PARTICIPANT_KEYS:
        ss.pop(key, None)
    history.clear()


def require_participant(cm, history, researcher_mode):
    """Shows the login box and stops the page until ID + password are correct."""
    if st.session_state.get("participant_id"):
        return
    st.title("AI interaction study")
    with st.form("login_form"):
        raw_id = st.text_input("Participant ID")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in")
    if submitted:
        pid = normalise_participant_id(raw_id)
        if pid and _is_locked(pid):
            st.error("Too many incorrect attempts. Please wait a few minutes and try again.")
        elif pid and password and authenticate(pid, password):
            _failures().pop(pid, None)
            start_participant(pid, cm, history, researcher_mode)
            st.rerun()
        else:
            if pid:
                _record_failure(pid)
            st.error("ID or password is incorrect.")   # same message for both, on purpose
    st.stop()


def render_participant_bar(history):
    c1, c2 = st.columns([5, 1])
    c1.caption(f"Participant ID: {st.session_state['participant_id']}")
    c2.button("Log out", on_click=end_participant, args=(history,))
