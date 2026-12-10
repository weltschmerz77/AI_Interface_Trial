"""
THE SETTINGS REGISTRY  --  the single source of truth for every configurable variable.

Each experimental variable is described ONCE, here, as a `Setting`. The sidebar,
the defaults, the prompt builder and the log all read from this list.
To add a new variable later, add one entry to SETTINGS below.

`status` says how real a setting is:
  ACTIVE             - changing it genuinely changes behaviour today.
  BACKEND_DEPENDENT  - only works if the AI backend supports it (none yet).
  PLACEHOLDER        - shown in the UI but NOT implemented (none yet).
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any

ACTIVE = "active"
BACKEND_DEPENDENT = "backend_dependent"
PLACEHOLDER = "placeholder"

CATEGORIES = ["Conversational behaviour", "Interaction design"]


@dataclass(frozen=True)
class Setting:
    key: str                       # unique machine name, also used in presets + logs
    label: str                     # what the researcher sees
    category: str                  # must be one of CATEGORIES
    kind: str                      # "select" | "slider" | "toggle" | "text"
    default: Any
    options: tuple = ()            # for "select"
    min_value: float | None = None # for "slider"
    max_value: float | None = None
    step: float | None = None
    status: str = ACTIVE
    help: str = ""
    # For "select" settings: maps each option to a sentence added to the system prompt.
    prompt_fragments: dict = field(default_factory=dict)
    # For "text" settings: template such as "Extra rule: {value}".
    prompt_template: str = ""


SETTINGS: list[Setting] = [
    Setting(
        key="conversational_style", label="Conversational style",
        category="Conversational behaviour", kind="select", default="direct",
        options=("direct", "collaborative", "questioning"),
        help="Changes the instructions given to the AI about how to talk to the participant.",
        prompt_fragments={
            "direct": "Answer directly without asking questions back.",
            "collaborative": "Work with the user as a partner, using 'we' language where natural.",
            "questioning": "Ask one thoughtful clarifying question at the end of each reply.",
        },
    ),
    Setting(
        key="autonomy_choices", label="Offer choices after replies",
        category="Interaction design", kind="select", default="off",
        options=("off", "on"),
        help=("ON: after each reply, a second model call proposes 3 follow-up options the "
              "participant can click, plus a 'No thanks' button. The reply itself is unchanged."),
    ),
]

SETTINGS_BY_KEY = {s.key: s for s in SETTINGS}
DEFAULTS = {s.key: s.default for s in SETTINGS}
