"""AI RESPONSE GENERATION using a model running locally in Ollama."""
from __future__ import annotations
import os
import re
import requests
from .base import BaseBackend, BackendResult


class OllamaBackend(BaseBackend):
    name = "ollama"
    supported_settings: set = set()   # no model parameters wired up yet

    def __init__(self):
        host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        if not host.startswith("http"):          # Ollama often writes "127.0.0.1:11434"
            host = "http://" + host
        self.host = host.rstrip("/")
        self.model = os.getenv("OLLAMA_MODEL", "qwen3.5:4b")

    def status(self):
        """Returns (ok, message). Used by app.py to warn before any chat happens."""
        try:
            r = requests.get(f"{self.host}/api/tags", timeout=3)
            r.raise_for_status()
        except requests.exceptions.RequestException:
            return False, (f"Cannot reach Ollama at {self.host}. "
                           "Start it (open the Ollama app, or run `ollama serve` in a terminal).")
        installed = [m["name"] for m in r.json().get("models", [])]
        if not any(n == self.model or n.startswith(self.model + ":") for n in installed):
            return False, (f"Model '{self.model}' is not installed. Run: `ollama pull {self.model}`. "
                           f"Installed models: {', '.join(installed) or 'none'}. "
                           "To use another one, set the OLLAMA_MODEL environment variable.")
        return True, ""

    def generate(self, messages, system_prompt, config):
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system_prompt}] + messages,
            "stream": False,
            "think": False,   # Qwen3.x reasons by default; off = faster, more controlled.
                              # If Ollama returns an error about 'think', delete this line.
        }
        r = requests.post(f"{self.host}/api/chat", json=payload, timeout=300)
        r.raise_for_status()
        text = r.json()["message"]["content"]
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()  # safety net
        return BackendResult(text=text, model=self.model)