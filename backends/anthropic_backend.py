from __future__ import annotations
import os
from .base import BaseBackend, BackendResult


class AnthropicBackend(BaseBackend):
    name = "anthropic"
    supported_settings = {"temperature"}

    def __init__(self):
        import anthropic  # imported lazily so the app runs without it
        self._anthropic = anthropic
        self.client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
        self.model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")

    def generate(self, messages, system_prompt, config):
        kwargs = dict(model=self.model, max_tokens=1024,
                      system=system_prompt, messages=messages)
        applied = []
        try:
            resp = self.client.messages.create(temperature=config["temperature"], **kwargs)
            applied.append("temperature")
        except self._anthropic.BadRequestError as e:
            if "temperature" not in str(e).lower():
                raise
            resp = self.client.messages.create(**kwargs)  # model rejects temperature
        text = "".join(b.text for b in resp.content if b.type == "text")
        return BackendResult(text=text, model=self.model, applied_settings=applied)