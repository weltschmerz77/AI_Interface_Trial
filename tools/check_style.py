"""
Sanity check: does each conversational style change how the model replies?

Run from the project folder (Ollama must be running):
    python tools/check_style.py             # 1 reply per prompt per style
    python tools/check_style.py --repeats 3 # more replies = steadier averages

It sends the same questions to the model under each style, using the SAME code path
as the app (build_system_prompt -> backend.generate), then prints simple measures and
saves every reply to data/style_check_<time>.json so you can read them yourself.
These measures are a quick sanity check, not a scientific manipulation check.
"""
import argparse
import json
import re
import statistics
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from settings.schema import SETTINGS_BY_KEY, DEFAULTS            # noqa: E402
from backends.prompt_builder import build_system_prompt          # noqa: E402
from backends.ollama_backend import OllamaBackend                # noqa: E402

PROMPTS = [
    "How do I get better at public speaking?",
    "Can you explain what inflation is?",
    "I'm trying to decide between studying design or engineering.",
    "What's a good way to remember new vocabulary?",
]
COLLAB = re.compile(r"\b(we|we're|we'll|let's|us|our|together)\b", re.I)


def measures(text):
    return {"words": len(text.split()),
            "ends_with_question": text.rstrip().endswith("?"),
            "collaborative_words": len(COLLAB.findall(text))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=1)
    args = ap.parse_args()

    backend = OllamaBackend()
    ok, message = backend.status()
    if not ok:
        sys.exit(message)

    results = []
    for style in SETTINGS_BY_KEY["conversational_style"].options:
        config = dict(DEFAULTS, conversational_style=style)
        system_prompt = build_system_prompt(config)
        for prompt in PROMPTS:
            for _ in range(args.repeats):
                reply = backend.generate([{"role": "user", "content": prompt}], system_prompt, config).text
                results.append({"style": style, "prompt": prompt, "reply": reply, **measures(reply)})
                print(f"done: {style} | {prompt[:40]}")

    print("\n=== Averages per style ===")
    print(f"{'style':<14}{'mean words':>11}{'% ending in ?':>15}{'mean we/us words':>18}")
    for style in SETTINGS_BY_KEY["conversational_style"].options:
        rows = [r for r in results if r["style"] == style]
        print(f"{style:<14}{statistics.mean(r['words'] for r in rows):>11.0f}"
              f"{100 * sum(r['ends_with_question'] for r in rows) / len(rows):>14.0f}%"
              f"{statistics.mean(r['collaborative_words'] for r in rows):>18.1f}")

    out = Path(__file__).resolve().parent.parent / "data" / f"style_check_{datetime.now():%Y%m%d_%H%M%S}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nAll replies saved to {out}. Read some of them yourself.")


if __name__ == "__main__":
    main()
