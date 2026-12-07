"""FRONTEND: configuration controls. Built entirely from the settings registry."""
from __future__ import annotations
import streamlit as st
from settings.schema import SETTINGS, CATEGORIES, PLACEHOLDER
from settings.manager import widget_key
from experiment_log.logger import get_session_id, new_session_id, log_event


def _render_setting(cm, setting):
    label = setting.label + (" 🚧" if setting.status == PLACEHOLDER else "")
    wk = widget_key(setting.key)
    st.session_state.setdefault(wk, cm.get(setting.key))
    common = dict(key=wk, help=setting.help or None,
                  on_change=cm.on_widget_change, args=(setting.key,))
    if setting.kind == "select":
        st.selectbox(label, setting.options, **common)
    elif setting.kind == "slider":
        st.slider(label, setting.min_value, setting.max_value, step=setting.step, **common)
    elif setting.kind == "toggle":
        st.toggle(label, **common)
    elif setting.kind == "text":
        st.text_input(label, **common)


def render_sidebar(cm, history, backend):
    sb = st.sidebar
    sb.title("Configuration")

    for category in CATEGORIES:
        with sb.expander(category, expanded=True):
            for s in (x for x in SETTINGS if x.category == category):
                _render_setting(cm, s)

    with sb.expander("Session", expanded=True):
        c1, c2 = st.columns(2)
        c1.button("Reset settings", on_click=cm.reset, use_container_width=True)
        if c2.button("New session", use_container_width=True):
            log_event("session_end", turns=history.turn_count())
            history.clear()
            st.session_state["session_id"] = new_session_id()
            st.session_state["session_id_input"] = st.session_state["session_id"]
            log_event("session_start", config=cm.snapshot(), preset=cm.active_preset)
            st.rerun()
        st.session_state.setdefault("session_id_input", get_session_id())
        st.text_input("Session ID", key="session_id_input",
                      on_change=lambda: st.session_state.update(
                          session_id=st.session_state["session_id_input"].strip() or get_session_id()),
                      help="Edit to use a participant code. Applies to later log records.")

    sb.caption(f"Local model: {backend.model} (via Ollama)")
