"""
CONFIGURATION STATE AND MANAGEMENT.

ConfigManager is a thin wrapper around st.session_state. It knows nothing about
the UI layout, the AI model, or the log file format. Everything else asks it
"what is the current configuration?" via `snapshot()`.
"""
from __future__ import annotations
import json
from pathlib import Path
import streamlit as st
from .schema import SETTINGS, SETTINGS_BY_KEY, DEFAULTS

PRESET_FILE = Path(__file__).parent / "presets.json"
_CFG = "config"
_PRESET = "active_preset"
_MODIFIED = "preset_modified"


def load_presets() -> dict:
    """Load presets.json and validate every key/value against the registry."""
    presets = json.loads(PRESET_FILE.read_text(encoding="utf-8"))
    for name, preset in presets.items():
        for key, value in preset.get("values", {}).items():
            if key not in SETTINGS_BY_KEY:
                raise ValueError(f"Preset '{name}': unknown setting '{key}'")
            s = SETTINGS_BY_KEY[key]
            if s.kind == "select" and value not in s.options:
                raise ValueError(f"Preset '{name}': '{value}' is not a valid option for '{key}'")
    return presets


def widget_key(setting_key: str) -> str:
    return f"widget::{setting_key}"


class ConfigManager:
    def __init__(self, on_event=None):
        """on_event: optional function(event_type:str, **fields) used for logging."""
        self.presets = load_presets()
        self._on_event = on_event or (lambda *a, **k: None)
        if _CFG not in st.session_state:
            self._write_all(dict(DEFAULTS))
            st.session_state[_PRESET] = "default"
            st.session_state[_MODIFIED] = False

    # ---- reading ----
    def get(self, key):
        return st.session_state[_CFG][key]

    def snapshot(self) -> dict:
        """A copy of the full configuration right now (what gets logged)."""
        return dict(st.session_state[_CFG])

    @property
    def active_preset(self) -> str:
        return st.session_state[_PRESET]

    @property
    def modified(self) -> bool:
        return st.session_state[_MODIFIED]

    # ---- writing ----
    def _write_all(self, values: dict):
        st.session_state[_CFG] = dict(values)
        for k, v in values.items():          # keep the sidebar widgets in sync
            st.session_state[widget_key(k)] = v

    def on_widget_change(self, key: str):
        """Callback used by sidebar widgets."""
        new = st.session_state[widget_key(key)]
        old = st.session_state[_CFG][key]
        st.session_state[_CFG][key] = new
        st.session_state[_MODIFIED] = True
        self._on_event("config_change", setting=key, old=old, new=new,
                       preset=self.active_preset, source="manual")

    def apply_preset(self, name: str):
        values = dict(DEFAULTS)
        values.update(self.presets[name].get("values", {}))
        self._write_all(values)
        st.session_state[_PRESET] = name
        st.session_state[_MODIFIED] = False
        self._on_event("preset_applied", preset=name, config=values)

    def reset(self):
        self.apply_preset("default")
        st.session_state["preset_select"] = "default"
        self._on_event("config_reset")