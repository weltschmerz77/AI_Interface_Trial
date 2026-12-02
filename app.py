"""Entry point. Wires the modules together; contains no research logic itself.
Run with:  streamlit run app.py
"""
import streamlit as st
st.title("AI Interaction Research Interface")
st.write("Streamlit is rendering successfully.")
from settings.manager import ConfigManager
from conversation.history import ConversationHistory
from experiment_log.logger import log_event, get_session_id
from backends import list_backends, get_backend
from ui.sidebar import render_sidebar
from ui.chat import render_chat

st.set_page_config(page_title="AI Interaction Research Interface", layout="wide")

available, unavailable = list_backends()
st.session_state.setdefault("backend_name", available[-1])   # real model if available
if st.session_state["backend_name"] not in available:
    st.session_state["backend_name"] = "mock"


@st.cache_resource
def _backend(name):
    return get_backend(name)


backend = _backend(st.session_state["backend_name"])
cm = ConfigManager(on_event=log_event)
history = ConversationHistory()

if "session_logged" not in st.session_state:
    st.session_state["session_logged"] = True
    log_event("session_start", config=cm.snapshot(), preset=cm.active_preset)

render_sidebar(cm, history, backend, available, unavailable)
render_chat(cm, history, backend)