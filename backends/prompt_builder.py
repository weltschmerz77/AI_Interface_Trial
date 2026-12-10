"""
Turns a configuration snapshot into a system prompt. It is generic: it reads
`prompt_fragments` / `prompt_template` from the settings registry, so new
prompt-based variables need NO change in this file.
"""
from __future__ import annotations
from settings.schema import SETTINGS

# Applies to EVERY condition. Short replies are the biggest single speed-up for a local model,
# because writing time grows with reply length. Edit or delete the second sentence to change it.
BASE_PROMPT = ("You are a helpful conversational assistant. Keep replies concise, usually under "
               "150 words, unless the user asks for more detail.")


def build_system_prompt(config: dict) -> str:
    parts = [BASE_PROMPT]
    for s in SETTINGS:
        value = config.get(s.key)
        if s.kind == "select" and s.prompt_fragments:
            fragment = s.prompt_fragments.get(value, "")
            if fragment:
                parts.append(fragment)
        elif s.kind == "text" and s.prompt_template and value:
            parts.append(s.prompt_template.format(value=value))
    return " ".join(parts)
