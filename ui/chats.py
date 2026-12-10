"""FRONTEND: chat history panel (sidebar). A 'New chat' button and this participant's chats.
Each chat has its own conversation and its own memory; chats are restored from the log file."""
from __future__ import annotations
import streamlit as st
from experiment_log.logger import read_participant_file, log_event, new_chat_id


def _open_chat(chat_id, history):
    ss = st.session_state
    chat = read_participant_file(ss["participant_id"])["chats"].get(chat_id)
    history.load(chat["messages"] if chat else [])
    ss["chat_id"] = chat_id
    ss["choices"] = chat["choices"] if chat else None
    ss["revising"] = False
    ss["pending"] = None
    log_event("chat_opened")


def _new_chat(history):
    ss = st.session_state
    if not history.messages:                 # already on an empty chat; don't pile up empty ones
        return
    history.load([])
    ss["chat_id"] = new_chat_id()
    ss["choices"] = None
    ss["revising"] = False
    ss["pending"] = None
    log_event("new_chat")


def _quiet_button(label, **kwargs):
    try:
        return st.sidebar.button(label, type="tertiary", **kwargs)
    except Exception:                        # older Streamlit has no 'tertiary' type
        return st.sidebar.button(label, **kwargs)


def render_chat_list(history):
    ss = st.session_state
    st.sidebar.subheader("Chats")
    st.sidebar.button("＋ New chat", key="new_chat", on_click=_new_chat, args=(history,))
    index = ss.get("chat_index", {})
    current = ss.get("chat_id")
    with st.sidebar:
        try:
            box = st.container(key="chatlist")    # the key lets style.py style the list
        except TypeError:
            box = st.container()
        with box:
            for cid, info in sorted(index.items(), key=lambda kv: kv[1]["last_time"], reverse=True)[:30]:
                label = ("● " if cid == current else "") + info["title"]
                try:
                    st.button(label, key=f"chat_{cid}", type="tertiary",
                              on_click=_open_chat, args=(cid, history))
                except Exception:
                    st.button(label, key=f"chat_{cid}", on_click=_open_chat, args=(cid, history))
