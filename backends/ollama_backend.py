"""AI RESPONSE GENERATION using a model running locally in Ollama.

Speed measures in this file (each fixes a cause of slow replies):
  * streaming       - words appear as they are written, instead of after the whole reply
  * keep_alive      - the model stays in memory (default 30 min, Ollama's default is 5)
  * warm_up()       - loads the model before the first participant sends anything
  * num_predict     - a ceiling on reply length, so one long answer cannot stall things
  * status() cache  - the 'is Ollama running?' check no longer runs on every click
  * choices call    - reuses the conversation prefix so Ollama's prompt cache still works
"""
from __future__ import annotations
import json
import os
import re
import time
import requests
from .base import BaseBackend, BackendResult

CHOICE_INSTRUCTION = (
    "[Instruction for this message only. Ignore any earlier style rules.] Write exactly 3 short "
    "options the USER could click to continue this conversation, phrased in the first person as "
    "something the user would say to you (for example: Give me a concrete example). Make them "
    "relevant to this conversation. Only offer things a text-only assistant can really do: "
    "explain in more detail, give an example, summarise, simplify, compare, suggest what to ask "
    "next, or suggest search terms the user could look up themselves. Never offer to search the "
    "web, provide links, citations, sources, or open files. Write one option per line, maximum 8 "
    "words each, no numbering, no quotation marks, nothing else."
)
# Safety filter: the local model cannot fetch real sources, so never show such offers.
_BLOCKED = re.compile(r"\b(sources?|citations?|references?|links?|urls?|websites?|internet|google|search the)\b", re.I)

_OK_UNTIL = 0.0   # status() is not repeated for 30 s after a successful check


def _strip_thinking(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def clean_options(text: str, limit: int = 3) -> list:
    """Turn the model's raw text into a clean list of short options."""
    options = []
    for line in text.splitlines():
        line = re.sub(r"^[\s\-\*\d\.\)\u2022]+", "", line).strip().strip("\"'\u201c\u201d")
        if not line or line.endswith(":") or len(line.split()) > 12 or _BLOCKED.search(line):
            continue
        if line.lower() not in (o.lower() for o in options):
            options.append(line)
    return options[:limit]


def _stats(j: dict) -> dict:
    """Ollama's own timing numbers (it reports nanoseconds)."""
    sec = lambda k: round(j.get(k, 0) / 1e9, 2)
    tokens, dur = j.get("eval_count", 0), j.get("eval_duration", 0)
    return {"load_s": sec("load_duration"), "prompt_tokens": j.get("prompt_eval_count", 0),
            "prompt_s": sec("prompt_eval_duration"), "reply_tokens": tokens,
            "reply_s": sec("eval_duration"), "tokens_per_s": round(tokens / (dur / 1e9), 1) if dur else None}


class ReplyStream:
    """Iterate to receive the reply piece by piece. After it is fully read, .text holds the
    clean reply and .stats Ollama's timing numbers."""

    def __init__(self, response, model):
        self._response, self.model = response, model
        self.text, self.stats = "", {}

    def __iter__(self):
        parts = []
        try:
            for line in self._response.iter_lines():
                if not line:
                    continue
                chunk = json.loads(line)
                if "error" in chunk:
                    raise RuntimeError(chunk["error"])
                piece = chunk.get("message", {}).get("content", "")
                if piece:
                    parts.append(piece)
                    yield piece
                if chunk.get("done"):
                    self.stats = _stats(chunk)
                    break
            self.text = _strip_thinking("".join(parts))
        finally:
            self._response.close()


class OllamaBackend(BaseBackend):
    name = "ollama"
    supported_settings: set = set()   # no model parameters wired up yet

    def __init__(self):
        host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        if not host.startswith("http"):          # Ollama often writes "127.0.0.1:11434"
            host = "http://" + host
        self.host = host.rstrip("/")
        self.model = os.getenv("OLLAMA_MODEL", "qwen3.5:4b")
        # How much conversation the model can 'see' at once (tokens). Changing this makes
        # Ollama reload the model, so keep it the same everywhere.
        self.num_ctx = int(os.getenv("OLLAMA_NUM_CTX", "8192"))
        self.keep_alive = os.getenv("OLLAMA_KEEP_ALIVE", "30m")          # time the model stays loaded
        self.max_reply_tokens = int(os.getenv("OLLAMA_MAX_REPLY_TOKENS", "600"))

    def status(self):
        """Returns (ok, message). Used by app.py to warn before any chat happens."""
        global _OK_UNTIL
        if time.time() < _OK_UNTIL:
            return True, ""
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
        _OK_UNTIL = time.time() + 30
        return True, ""

    def warm_up(self):
        """Load the model into memory now (run in the background when the app starts)."""
        try:
            requests.post(f"{self.host}/api/generate", timeout=300,
                          json={"model": self.model, "keep_alive": self.keep_alive,
                                "options": {"num_ctx": self.num_ctx}})
        except requests.exceptions.RequestException:
            pass

    def _payload(self, messages, stream, max_tokens):
        return {"model": self.model, "messages": messages, "stream": stream,
                "keep_alive": self.keep_alive,
                "think": False,   # Qwen3.x reasons by default; off = faster, more controlled.
                                  # If Ollama returns an error about 'think', delete this line.
                "options": {"num_ctx": self.num_ctx, "num_predict": max_tokens}}

    def _chat(self, messages, timeout, max_tokens):
        r = requests.post(f"{self.host}/api/chat", timeout=timeout,
                          json=self._payload(messages, False, max_tokens))
        r.raise_for_status()
        j = r.json()
        return _strip_thinking(j["message"]["content"]), j

    def generate(self, messages, system_prompt, config):
        """Whole reply at once (used by the command-line tools)."""
        text, j = self._chat([{"role": "system", "content": system_prompt}] + messages,
                             300, self.max_reply_tokens)
        return BackendResult(text=text, model=self.model, stats=_stats(j))

    def generate_stream(self, messages, system_prompt, config):
        """Reply piece by piece (used by the chat). Returns a ReplyStream."""
        r = requests.post(f"{self.host}/api/chat", stream=True, timeout=(5, 300),
                          json=self._payload([{"role": "system", "content": system_prompt}] + messages,
                                             True, self.max_reply_tokens))
        r.raise_for_status()
        return ReplyStream(r, self.model)

    def suggest_choices(self, messages, system_prompt):
        """Propose up to 3 follow-up options. `messages` must end with the AI's latest reply.
        It sends the SAME system prompt and conversation as the reply did, plus one extra
        instruction at the end, so Ollama can reuse its cached reading of the conversation."""
        text, _ = self._chat([{"role": "system", "content": system_prompt}] + messages
                             + [{"role": "user", "content": CHOICE_INSTRUCTION}], 120, 80)
        return clean_options(text)
