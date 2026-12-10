"""Entry point. Wires the modules together; contains no research logic itself.

Participants:  streamlit run app.py                    (log in with ID + password;
                                                        sees only the chat list in the sidebar)
Researcher:    RESEARCHER_MODE=1 streamlit run app.py  (same login, plus the settings panel)
"""
import os
import threading
import streamlit as st
from settings.manager import ConfigManager
from conversation.history import ConversationHistory
from experiment_log.logger import log_event
from backends import get_backend
from ui.style import apply_style
from ui.login import require_participant, render_participant_bar
from ui.chats import render_chat_list
from ui.sidebar import render_sidebar
from ui.chat import render_chat

RESEARCHER_MODE = os.getenv("RESEARCHER_MODE") == "1"

st.set_page_config(page_title="AI Interaction Research Interface", layout="wide")
apply_style()


@st.cache_resource
def _warm_up_once(model):
    """Load the model in the background when the server starts, so the first reply isn't slow."""
    threading.Thread(target=get_backend().warm_up, daemon=True).start()
    return True


backend = get_backend()
_warm_up_once(backend.model)
cm = ConfigManager(on_event=log_event)
history = ConversationHistory()

require_participant(cm, history, RESEARCHER_MODE)   # stops here until logged in

render_chat_list(history)
if RESEARCHER_MODE:
    render_sidebar(cm, history, backend)

ok, message = backend.status()
if not ok:
    st.title("AI interaction research interface")
    st.error(message)
    st.stop()

render_participant_bar(history)
render_chat(cm, history, backend, RESEARCHER_MODE)
