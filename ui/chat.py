"""FRONTEND: chat area.

One "query" = one submission to the AI. A query is either typed, a clicked choice
button, or a revision (the participant edits their last question with the pen icon).
"""
from __future__ import annotations
import os
import time
from datetime import datetime, timezone
import streamlit as st
from backends.prompt_builder import build_system_prompt
from conversation.history import format_timestamp
from experiment_log.logger import log_event, chat_title

# How much earlier conversation is sent to the model each time (characters, ~4 per token).
MAX_CONTEXT_CHARS = int(os.getenv("MAX_CONTEXT_CHARS", "24000"))


def _seconds_since(t):
    return None if t is None else round((datetime.now(timezone.utc) - t).total_seconds(), 2)


def _timestamp(iso):
    """Small, faint timestamp under a message (styled by .msg-time in ui/style.py)."""
    st.markdown(f'<div class="msg-time">{format_timestamp(iso)}</div>', unsafe_allow_html=True)


def _quiet_button(label, **kwargs):
    """A borderless button. Older Streamlit versions lack type='tertiary'; then use a normal one."""
    try:
        return st.button(label, type="tertiary", **kwargs)
    except Exception:
        return st.button(label, **kwargs)


# ---------- button callbacks (they run before the page re-runs) ----------
def _choose(option):
    st.session_state["pending"] = {"text": option, "source": "choice_button", "is_revision": False}


def _decline():
    ss = st.session_state
    choices = ss.get("choices")
    if choices:
        log_event("choices_declined", query_number=choices["query_number"],
                  options=choices["options"])
    ss["choices"] = None


def _open_revision():
    st.session_state["revising"] = True


def _cancel_revision():
    st.session_state["revising"] = False


def _send_revision(history):
    ss = st.session_state
    new_text = (ss.get("revise_text") or "").strip()
    ss["revising"] = False
    if new_text and new_text != history.last_user_message():   # unchanged text is not a revision
        ss["pending"] = {"text": new_text, "source": "typed", "is_revision": True}


def _show_message(m, researcher_mode, history, editable):
    with st.chat_message(m["role"]):
        if editable and st.session_state.get("revising"):      # edit in place, inside the bubble
            st.text_area("Edit your question", value=m["content"], key="revise_text",
                         label_visibility="collapsed")
            c1, c2, _ = st.columns([1, 1, 6])
            c1.button("Send", key="send_revision", on_click=_send_revision, args=(history,))
            c2.button("Cancel", key="cancel_revision", on_click=_cancel_revision)
            return
        st.write(m["content"])
        _timestamp(m["timestamp"])
        if editable:
            _quiet_button(":material/edit:", key="edit_last",
                          help="Edit your last question", on_click=_open_revision)
        if researcher_mode and m["role"] == "assistant" and m["meta"]:
            meta = m["meta"]
            with st.expander("Details (researcher view)"):
                st.caption(f"Preset: {meta.get('preset')} · Model: {meta.get('model')} · "
                           f"Total: {(meta.get('latency_s') or 0):.1f}s · "
                           f"First word after: {(meta.get('first_token_s') or 0):.1f}s")
                stats = meta.get("ollama_stats") or {}
                if stats:
                    st.caption(f"Ollama: model load {stats.get('load_s')}s · read "
                               f"{stats.get('prompt_tokens')} tokens in {stats.get('prompt_s')}s · wrote "
                               f"{stats.get('reply_tokens')} tokens at {stats.get('tokens_per_s')} tokens/s")
                if meta.get("messages_sent") is not None:
                    st.caption(f"Messages sent to the model: {meta['messages_sent']} of "
                               f"{len(history.messages)} (older ones cut: {meta.get('history_truncated')})")
                st.markdown("**System prompt sent:**")
                st.code(meta.get("system_prompt") or "", language=None)
                st.markdown("**Config snapshot:**")
                st.json(meta.get("config") or {}, expanded=False)
                st.markdown("**Choices offered:**")
                st.write(meta.get("choices_shown") or "none")
                if meta.get("choices_error"):
                    st.warning(f"Choice generation failed: {meta['choices_error']}")


def _followup_container():
    try:
        return st.container(key="followups")      # the key lets style.py target it
    except TypeError:                             # very old Streamlit versions
        return st.container()


def _render_choices(history):
    """Follow-up option buttons under the latest AI reply (only in the 'choices on' condition)."""
    ss = st.session_state
    choices = ss.get("choices")
    if (not choices or not choices["options"] or ss.get("revising") or not history.messages
            or history.messages[-1]["role"] != "assistant"):
        return
    options = choices["options"]
    with _followup_container():
        st.caption("Would you like to…")
        cols = st.columns(len(options) + 1)       # one row: the options, then 'No thanks'
        for col, (i, option) in zip(cols, enumerate(options)):
            col.button(option, key=f"choice_{choices['query_number']}_{i}",
                       on_click=_choose, args=(option,))
        cols[-1].button("No thanks, I'll continue myself",
                        key=f"decline_{choices['query_number']}", on_click=_decline)


def _process(cm, history, backend, pending, revises):
    """Handle one query end to end: count it, log it, stream the reply, log it, then options."""
    ss = st.session_state
    now = datetime.now(timezone.utc)
    since_query = _seconds_since(ss.get("last_query_time"))        # None for first query of a visit
    since_response = _seconds_since(ss.get("last_response_time"))  # participant's time to react
    if pending["is_revision"]:
        ss["revision_count"] = ss.get("revision_count", 0) + 1
    ss["query_count"] = ss.get("query_count", 0) + 1
    query_number = ss["query_count"]
    ss["last_query_time"] = now
    ss["choices"] = None
    ss["revising"] = False

    config = cm.snapshot()                       # frozen for THIS query
    preset, modified = cm.active_preset, cm.modified
    system_prompt = build_system_prompt(config)

    first_in_chat = not history.messages
    user_msg = history.add("user", pending["text"])
    index = ss.setdefault("chat_index", {})      # the sidebar's list of chats
    chat_id = ss.get("chat_id")
    if first_in_chat or chat_id not in index:
        index[chat_id] = {"title": chat_title(pending["text"]), "last_time": user_msg["timestamp"]}
    else:
        index[chat_id]["last_time"] = user_msg["timestamp"]
    with st.chat_message("user"):
        st.write(pending["text"])
        _timestamp(user_msg["timestamp"])
    log_event("user_message", query_number=query_number, source=pending["source"],
              is_revision=pending["is_revision"], revises_query_number=revises,
              total_revisions=ss["revision_count"], visit_number=ss.get("visit_number"),
              seconds_since_previous_query=since_query,
              seconds_since_last_response=since_response,
              first_query_this_visit=since_query is None,
              message_timestamp=user_msg["timestamp"], content=pending["text"])

    sent = history.as_api_messages(MAX_CONTEXT_CHARS)       # the model's memory of THIS chat
    truncated = len(sent) < len(history.messages)
    with st.chat_message("assistant"):
        waiting = st.empty()
        waiting.caption("Thinking…")
        try:
            timing = {}
            start = time.perf_counter()
            stream = backend.generate_stream(sent, system_prompt, config)

            def pieces():                          # clears 'Thinking…' when the first word arrives
                for piece in stream:
                    if "first" not in timing:
                        timing["first"] = round(time.perf_counter() - start, 2)
                        waiting.empty()
                    yield piece

            st.write_stream(pieces())              # words appear as they are written
            latency = time.perf_counter() - start
            waiting.empty()
            text = stream.text
            if not text:
                raise RuntimeError("The model returned an empty reply.")
        except Exception as e:                     # show errors, don't crash
            waiting.empty()
            st.error(f"Backend error: {e}")
            log_event("backend_error", query_number=query_number, error=str(e))
            return

        meta = {"preset": preset, "preset_modified": modified, "config": config,
                "system_prompt": system_prompt, "model": stream.model,
                "backend": backend.name, "latency_s": latency, "first_token_s": timing.get("first"),
                "ollama_stats": stream.stats,
                "messages_sent": len(sent), "history_truncated": truncated}
        reply = history.add("assistant", text, meta)
        ss["last_response_time"] = datetime.now(timezone.utc)
        index[chat_id]["last_time"] = reply["timestamp"]
        log_event("assistant_response", query_number=query_number,
                  visit_number=ss.get("visit_number"), message_timestamp=reply["timestamp"],
                  content=text, **meta)

        # Options are made AFTER the reply is already shown and saved, so they never delay it.
        if config.get("autonomy_choices", "off") == "on":
            options, error, started = [], None, time.perf_counter()
            try:
                with st.spinner("Preparing options…"):
                    options = backend.suggest_choices(
                        sent + [{"role": "assistant", "content": text}], system_prompt)
            except Exception as e:                 # the reply is fine without options
                error = str(e)
            elapsed = round(time.perf_counter() - started, 2)
            meta.update(choices_shown=options, choices_error=error, choices_latency_s=elapsed)
            ss["choices"] = {"options": options, "query_number": query_number} if options else None
            log_event("choices_generated", query_number=query_number, choices_shown=options,
                      choices_error=error, choices_latency_s=elapsed)
    st.rerun()


def render_chat(cm, history, backend, researcher_mode):
    ss = st.session_state
    st.title("AI interaction research interface")

    # st.chat_input always sits at the bottom of the page, wherever it is called.
    typed = st.chat_input("Type a message")
    pending = ss.pop("pending", None)            # set by a button callback, if any
    if typed:
        pending = {"text": typed, "source": "typed", "is_revision": False}

    revises = None
    if pending and pending["is_revision"]:       # replace the old exchange BEFORE drawing
        revises = ss.get("query_count", 0)       # number of the query being replaced
        history.remove_last_exchange()

    msgs = history.messages
    last_user = max((i for i, m in enumerate(msgs) if m["role"] == "user"), default=None)
    can_edit = (not pending) and bool(msgs) and msgs[-1]["role"] == "assistant"
    for i, m in enumerate(msgs):
        _show_message(m, researcher_mode, history, editable=(can_edit and i == last_user))

    if pending:
        _process(cm, history, backend, pending, revises)
    else:
        _render_choices(history)
