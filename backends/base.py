"""AI RESPONSE GENERATION: the interface every backend must follow."""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class BackendResult:
    text: str
    model: str
    applied_settings: list = field(default_factory=list)  # settings the backend really used


class BaseBackend:
    name = "base"
    # Settings (beyond the system prompt) that this backend genuinely honours.
    # The sidebar uses this to show honest badges, e.g. for 'temperature'.
    supported_settings: set = set()

    def generate(self, messages: list, system_prompt: str, config: dict) -> BackendResult:
        raise NotImplementedError