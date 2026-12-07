# AI Interaction Research Interface (minimal version)

1. Install Ollama (https://ollama.com) and download a model:  `ollama pull llama3.2`
2. `pip install -r requirements.txt`
3. `streamlit run app.py`

Use another model: set the environment variable `OLLAMA_MODEL` (e.g. `OLLAMA_MODEL=mistral`).
Ollama on another address: set `OLLAMA_HOST`.
Logs: `data/logs/<session_id>.jsonl`.

## Files
- `settings/schema.py`  every setting, defined once (currently only conversational style)
- `settings/presets.json`  named bundles of settings (currently only "default")
- `settings/manager.py`  holds current settings in session state; reset
- `backends/ollama_backend.py`  talks to the local model
- `backends/prompt_builder.py`  turns settings into the system prompt
- `conversation/history.py`  stores messages
- `experiment_log/logger.py`  writes the research log
- `ui/sidebar.py`, `ui/chat.py`  the screen
- `app.py`  starts everything

## Adding a setting
Add one `Setting(...)` to `SETTINGS` in `settings/schema.py`. For a dropdown that
changes the AI's wording, give it `prompt_fragments`. Nothing else needs editing.
