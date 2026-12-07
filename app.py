"""Entry point. Wires the modules together; contains no research logic itself.
Run with:  streamlit run app.py   (Ollama must be running)
"""
import streamlit as st
from settings.manager import ConfigManager
from conversation.history import ConversationHistory
from experiment_log.logger import log_event
from backends import get_backend
from ui.sidebar import render_sidebar
from ui.chat import render_chat

st.set_page_config(page_title="AI Interaction Research Interface", layout="wide")

backend = get_backend()
cm = ConfigManager(on_event=log_event)
history = ConversationHistory()

if "session_logged" not in st.session_state:
    st.session_state["session_logged"] = True
    log_event("session_start", config=cm.snapshot(), preset=cm.active_preset)

render_sidebar(cm, history, backend)

ok, message = backend.status()
if not ok:
    st.title("AI interaction research interface")
    st.error(message)
    st.stop()

render_chat(cm, history, backend)
