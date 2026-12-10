"""FRONTEND: researcher configuration panel (only shown when RESEARCHER_MODE=1)."""
from __future__ import annotations
import streamlit as st
from settings.schema import SETTINGS, CATEGORIES, PLACEHOLDER
from settings.manager import widget_key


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
    sb.title("Researcher panel")
    sb.caption("Only visible when RESEARCHER_MODE=1. Participants never see this.")

    for category in CATEGORIES:
        with sb.expander(category, expanded=True):
            for s in (x for x in SETTINGS if x.category == category):
                _render_setting(cm, s)

    with sb.expander("Participant data", expanded=True):
        ss = st.session_state
        st.write(f"ID: **{ss['participant_id']}**  (visit {ss.get('visit_number')})")
        st.write(f"Queries so far: **{ss.get('query_count')}**")
        st.write(f"Revisions so far: **{ss.get('revision_count')}**")
        st.write(f"Active preset: {cm.active_preset}{' (modified)' if cm.modified else ''}")
        st.button("Reset settings", on_click=cm.reset)

    sb.caption(f"Local model: {backend.model} (via Ollama)")
