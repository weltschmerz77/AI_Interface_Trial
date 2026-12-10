"""FRONTEND: look and feel (font, colours, spacing). Injects CSS into the page.
All visual tweaks live here, so you can adjust them without touching the logic."""
import streamlit as st

FONT_STACK = '"Times New Roman", Times, "Liberation Serif", serif'

# Avatar colours (white icon on a coloured square). Change these two to taste.
USER_AVATAR_BG = "#2f4f6f"        # slate blue
ASSISTANT_AVATAR_BG = "#b5532c"   # burnt orange

CSS = f"""
<style>
/* ---------- Font: Times New Roman. Icons and code blocks are left alone. ---------- */
html, body, .stApp, .stApp p, .stApp li, .stApp label,
.stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp textarea, .stApp input, .stApp button, .stApp select,
.stApp [data-baseweb="select"] div,
.stApp [data-testid="stCaptionContainer"],
.stApp [data-testid="stMarkdownContainer"] {{
    font-family: {FONT_STACK} !important;
}}

/* ---------- Lighter typography ---------- */
.stApp h1 {{ font-size: 1.8rem !important; font-weight: 400 !important; }}
[data-testid="stChatMessage"] p,
[data-testid="stChatMessage"] li {{ font-size: 1.05rem; line-height: 1.6; }}
[data-testid="stChatMessage"] p {{ opacity: 0.92; }}
[data-testid="stChatMessage"] h1 {{ font-size: 1.35rem !important; }}
[data-testid="stChatMessage"] h2 {{ font-size: 1.2rem !important; }}
[data-testid="stChatMessage"] h3,
[data-testid="stChatMessage"] h4 {{ font-size: 1.1rem !important; }}

/* ---------- Timestamps: small and faint ---------- */
.msg-time {{ font-size: 0.72rem; opacity: 0.5; line-height: 1.2; margin-top: 0.1rem; }}

/* ---------- Avatars: same icons, stronger and different colours ---------- */
[data-testid="stChatMessageAvatarUser"],
[data-testid="chatAvatarIcon-user"] {{ background-color: {USER_AVATAR_BG} !important; }}
[data-testid="stChatMessageAvatarAssistant"],
[data-testid="chatAvatarIcon-assistant"] {{ background-color: {ASSISTANT_AVATAR_BG} !important; }}
[data-testid="stChatMessageAvatarUser"] *,
[data-testid="stChatMessageAvatarAssistant"] *,
[data-testid="chatAvatarIcon-user"] *,
[data-testid="chatAvatarIcon-assistant"] * {{ color: #ffffff !important; fill: #ffffff !important; }}

/* ---------- Follow-up buttons: one compact row of small rounded chips ---------- */
.st-key-followups [data-testid="stVerticalBlock"] {{ gap: 0.4rem !important; }}
.st-key-followups [data-testid="stHorizontalBlock"] {{ gap: 0.4rem !important; flex-wrap: wrap; }}
.st-key-followups [data-testid="stColumn"],
.st-key-followups [data-testid="column"] {{
    flex: 0 0 auto !important; width: auto !important; min-width: 0 !important;
}}
.st-key-followups button {{
    padding: 0.2rem 0.75rem !important; min-height: 0 !important;
    border-radius: 999px !important; line-height: 1.35;
}}
.st-key-followups button p {{ font-size: 0.9rem !important; }}
[class*="st-key-decline_"] button {{ opacity: 0.6; border-style: dashed !important; }}
[class*="st-key-decline_"] button:hover {{ opacity: 1; }}

/* ---------- Chat history list (sidebar) ---------- */
.st-key-new_chat button, .st-key-chatlist button {{ width: 100%; justify-content: flex-start; text-align: left; }}
.st-key-chatlist [data-testid="stVerticalBlock"] {{ gap: 0.1rem !important; }}
.st-key-chatlist button {{ padding: 0.25rem 0.5rem !important; min-height: 0 !important; }}
.st-key-chatlist button p {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}

/* ---------- Quiet pen icon under the participant's last message ---------- */
.st-key-edit_last button {{
    opacity: 0.45;
    border: none !important;
    background: transparent !important;
    box-shadow: none !important;
    min-height: 0 !important;
    padding: 0.1rem 0.4rem !important;
}}
.st-key-edit_last button:hover {{ opacity: 1; }}
</style>
"""


def apply_style():
    st.markdown(CSS, unsafe_allow_html=True)
