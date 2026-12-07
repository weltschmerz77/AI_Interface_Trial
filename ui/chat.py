"""FRONTEND: chat area. Orchestrates one turn: config -> prompt -> backend -> log."""
from __future__ import annotations
import time
import streamlit as st
from backends.prompt_builder import build_system_prompt
from experiment_log.logger import log_event


def _show_message(m):
    with st.chat_message(m["role"]):
        st.write(m["content"])
        if m["role"] == "assistant" and m["meta"]:
            with st.expander("Details (researcher view)"):
                st.caption(f"Model: {m['meta']['model']} · "
                           f"Generation: {m['meta']['latency_s']:.1f}s")
                st.markdown("**System prompt sent:**")
                st.code(m["meta"]["system_prompt"], language=None)
                st.markdown("**Config snapshot:**")
                st.json(m["meta"]["config"], expanded=False)


def render_chat(cm, history, backend):
    st.title("AI interaction research interface")
    for m in history.messages:
        _show_message(m)

    user_text = st.chat_input("Type a message")
    if not user_text:
        return

    config = cm.snapshot()                       # frozen for THIS turn
    preset, modified = cm.active_preset, cm.modified
    system_prompt = build_system_prompt(config)

    history.add("user", user_text)
    with st.chat_message("user"):
        st.write(user_text)
    log_event("user_message", turn=history.turn_count(), content=user_text)

    with st.chat_message("assistant"):
        try:
            with st.spinner("Thinking…"):          # local models can be slow
                start = time.perf_counter()
                result = backend.generate(history.as_api_messages(), system_prompt, config)
                latency = time.perf_counter() - start
        except Exception as e:                     # show errors, don't crash
            st.error(f"Backend error: {e}")
            log_event("backend_error", turn=history.turn_count(), error=str(e))
            return

    meta = {"preset": preset, "preset_modified": modified, "config": config,
            "system_prompt": system_prompt, "model": result.model,
            "backend": backend.name, "latency_s": latency}
    history.add("assistant", result.text, meta)
    log_event("assistant_response", turn=history.turn_count(), content=result.text, **meta)
    st.rerun()
