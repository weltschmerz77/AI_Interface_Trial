# AI Interaction Research Interface

## One-time setup
1. Install Ollama, then `ollama pull qwen3.5:4b`
2. `pip install -r requirements.txt`
3. Create participants (see below). Nobody can log in until you do.

## Participants
    python tools/manage_participants.py add TEST01                 # asks for a password
    python tools/manage_participants.py generate --count 20 --prefix P --presets default,choices_on
    python tools/manage_participants.py list

## Run
Participants:   streamlit run app.py
Researcher:     RESEARCHER_MODE=1 streamlit run app.py      (Windows PowerShell: $env:RESEARCHER_MODE="1"; streamlit run app.py)

Data: data/participants/<ID>.jsonl (one file per participant; also restores their conversation).
Style check: python tools/check_style.py
Optional environment variables: OLLAMA_MODEL, OLLAMA_HOST, OLLAMA_NUM_CTX (default 8192), MAX_CONTEXT_CHARS (default 24000).


To add participants: **python tools/manage_participants.py list**
Then set the username and password via terminal, later log in with this detail

To reset password: **python tools/manage_participants.py add TEST01 --preset default**
To see the current list of participants: **python tools/manage_participants.py list**