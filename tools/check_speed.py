"""
Find out how fast replies are, and why they might be slow. Run from the project folder.

  python tools/check_speed.py          Live test against Ollama (a few minutes).
  python tools/check_speed.py --logs   Summarise reply times from your participant logs (instant).

The live test uses the same model, context size and keep-alive as the app. It asks Ollama for
its own timing numbers, which split a reply's time into: loading the model, reading the
prompt (the conversation so far), and writing the reply.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backends.ollama_backend import OllamaBackend, CHOICE_INSTRUCTION    # noqa: E402
from backends.prompt_builder import build_system_prompt                  # noqa: E402
from settings.schema import DEFAULTS                                     # noqa: E402


def chat(b, messages):
    start = time.perf_counter()
    r = requests.post(f"{b.host}/api/chat", timeout=900, json=b._payload(messages, False, b.max_reply_tokens))
    r.raise_for_status()
    return r.json(), time.perf_counter() - start


def show(label, j, wall):
    sec = lambda k: j.get(k, 0) / 1e9
    rate = j.get("eval_count", 0) / sec("eval_duration") if sec("eval_duration") else 0
    print(f"{label:<32} total {wall:5.1f}s | model load {sec('load_duration'):4.1f}s | "
          f"read {j.get('prompt_eval_count', 0):5d} tok in {sec('prompt_eval_duration'):5.1f}s | "
          f"write {j.get('eval_count', 0):4d} tok in {sec('eval_duration'):5.1f}s ({rate:4.1f} tok/s)")
    return {"load": sec("load_duration"), "read_tok": j.get("prompt_eval_count", 0),
            "read_s": sec("prompt_eval_duration"), "rate": rate,
            "thinking": bool(j.get("message", {}).get("thinking"))}


def filler_history(chars):
    msgs, total, i = [], 0, 1
    while total < chars:
        q = f"Question {i}: tell me something about topic number {i}, such as how people learn and remember things."
        a = (f"Answer {i}: here is a fairly typical reply about topic {i}. People learn through practice, "
             "spaced repetition, sleep and feedback, and they remember best what they connect to what they already know. ") * 2
        msgs += [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
        total += len(q) + len(a)
        i += 1
    return msgs


def live_test(long_chars):
    b = OllamaBackend()
    ok, message = b.status()
    if not ok:
        sys.exit(message)
    print(f"Model: {b.model} | context (num_ctx): {b.num_ctx} | keep-alive: {b.keep_alive} | "
          f"max reply tokens: {b.max_reply_tokens}\n")
    sysA = build_system_prompt(DEFAULTS)
    sysmsg = {"role": "system", "content": sysA}
    short = [sysmsg, {"role": "user", "content": "Say hello in one sentence."}]
    hist = filler_history(long_chars)
    ask = lambda q: {"role": "user", "content": q}

    requests.post(f"{b.host}/api/generate", json={"model": b.model, "keep_alive": 0}, timeout=60)
    time.sleep(3)                                       # model is now unloaded
    r1 = show("1 cold start (short prompt)", *chat(b, short))
    r2 = show("2 warm (short prompt)", *chat(b, short))
    r3 = show(f"3 long chat ({long_chars} chars)", *chat(b, [sysmsg] + hist + [ask("Summarise our chat in one line.")]))
    r4 = show("4 same chat, new question", *chat(b, [sysmsg] + hist + [ask("Give me a one-line tip.")]))
    r5 = show("5 options call (as in the app)", *chat(b, [sysmsg] + hist + [ask("Give me a one-line tip."),
              {"role": "assistant", "content": "Practise a little every day."}, ask(CHOICE_INSTRUCTION)]))
    r6 = show("6 next question after options", *chat(b, [sysmsg] + hist + [ask("Give me a one-line tip."),
              {"role": "assistant", "content": "Practise a little every day."}, ask("And another tip?")]))

    print("\n--- Where the model is running (Ollama /api/ps) ---")
    gpu_pct = 100
    for m in requests.get(f"{b.host}/api/ps", timeout=5).json().get("models", []):
        size, vram = m.get("size", 0), m.get("size_vram", 0)
        gpu_pct = 100 * vram / size if size else 100
        print(f"{m['name']}: {size / 1e9:.1f} GB in memory, {gpu_pct:.0f}% on GPU, "
              f"context {m.get('context_length', '?')}, stays loaded until {m.get('expires_at', '?')}")

    print("\n--- What this suggests ---")
    if r1["load"] > 3:
        print(f"* Cold start costs {r1['load']:.1f}s. The app now warms the model up at start-up and keeps it "
              f"loaded for {b.keep_alive}, so participants should rarely hit this.")
    if r2["rate"] and r2["rate"] < 10:
        print(f"* Slow writing speed ({r2['rate']:.1f} tokens/s) even when warm: a hardware/memory limit. "
              f"A 150-word reply (~200 tokens) takes ~{200 / r2['rate']:.0f}s. A smaller model is the main remedy.")
    if gpu_pct < 95:
        print(f"* Only {gpu_pct:.0f}% of the model is on the GPU; the rest runs on the slower CPU. "
              "Close other apps or try a smaller context (OLLAMA_NUM_CTX=4096).")
    if r3["read_s"] > 3:
        print(f"* Reading a long conversation costs time: {r3['read_tok']} tokens took {r3['read_s']:.1f}s.")
    if r3["read_tok"]:
        if r4["read_tok"] >= 0.5 * r3["read_tok"]:
            print("* Prompt caching does not seem to be working: step 4 re-read the whole conversation, so "
                  "every reply re-reads everything. Check your Ollama version (update it).")
        else:
            print("* Prompt caching works (step 4 re-read far less than step 3).")
            if r5["read_tok"] > 0.5 * r3["read_tok"] or r6["read_tok"] > 0.5 * r3["read_tok"]:
                print("* The options call or the reply after it re-read most of the conversation, so the cache "
                      "is not being shared between them. Turn 'Offer choices' off to compare speeds.")
    if any(r["thinking"] for r in (r1, r2, r3, r4, r5, r6)):
        print("* The model still produces hidden 'thinking' text despite think=False. That wastes time.")
    print("\nAlso check Activity Monitor > Memory: red/yellow 'memory pressure' means swapping, which slows everything.")


def log_summary():
    files = sorted((ROOT / "data" / "participants").glob("*.jsonl"))
    if not files:
        sys.exit("No participant logs found in data/participants/.")
    rows = []
    for f in files:
        gaps, choices = {}, {}
        recs = []
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                recs.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        for rec in recs:
            if rec.get("event") == "user_message":
                gaps[rec.get("query_number")] = rec.get("seconds_since_last_response")
            elif rec.get("event") == "choices_generated":
                choices[rec.get("query_number")] = rec.get("choices_latency_s") or 0
        for rec in recs:
            if rec.get("event") == "assistant_response" and rec.get("latency_s") is not None:
                q = rec.get("query_number")
                rows.append({"who": f.stem, "q": q, "reply_s": rec["latency_s"],
                             "first_s": rec.get("first_token_s"),
                             "choices_s": choices.get(q, rec.get("choices_latency_s") or 0),
                             "msgs": rec.get("messages_sent"),
                             "words": len((rec.get("content") or "").split()), "idle_s": gaps.get(q)})
    n = len(rows)
    mean = lambda k: sum((r[k] or 0) for r in rows) / n
    print(f"{n} replies from {len(files)} participant file(s)")
    print(f"mean total reply time {mean('reply_s'):.1f}s | mean time to first word "
          f"{mean('first_s'):.1f}s (new logs only) | mean reply length {mean('words'):.0f} words\n")
    print("Slowest 8 replies:")
    print(f"{'who':<10}{'query':>6}{'total s':>9}{'1st word s':>12}{'options s':>11}{'msgs sent':>11}{'words':>7}{'idle before (s)':>17}")
    for r in sorted(rows, key=lambda r: r["reply_s"], reverse=True)[:8]:
        idle = "-" if r["idle_s"] is None else f"{r['idle_s']:.0f}"
        first = "-" if r["first_s"] is None else f"{r['first_s']:.1f}"
        print(f"{r['who']:<10}{r['q']:>6}{r['reply_s']:>9.1f}{first:>12}{r['choices_s']:>11.1f}"
              f"{str(r['msgs']):>11}{r['words']:>7}{idle:>17}")
    print("\nHow to read it: '1st word' is what the participant actually waits before text appears. A big "
          "'idle before' (over ~1800 s with the new 30-minute keep-alive) points to a cold start; many 'msgs sent' "
          "point to long-chat reading; many 'words' point to long answers. 'options s' no longer delays the reply.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--logs", action="store_true", help="summarise reply times from the logs instead")
    ap.add_argument("--long-chars", type=int, default=12000, help="size of the long-conversation test")
    args = ap.parse_args()
    log_summary() if args.logs else live_test(args.long_chars)
