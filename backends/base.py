"""AI RESPONSE GENERATION: the interface every backend must follow."""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class BackendResult:
    text: str
    model: str
    applied_settings: list = field(default_factory=list)  # settings the backend really used
    stats: dict = field(default_factory=dict)             # timing numbers, if the backend reports them


class BaseBackend:
    name = "base"
    # Settings (beyond the system prompt) that this backend genuinely honours.
    supported_settings: set = set()

    def generate(self, messages: list, system_prompt: str, config: dict) -> BackendResult:
        raise NotImplementedError
