"""
Manage participants: IDs, passwords and which condition (preset) each is assigned to.
Run from the project folder:

  python tools/manage_participants.py add P001 --preset choices_on   (asks for a password)
  python tools/manage_participants.py add P001 --preset default --keep-password
  python tools/manage_participants.py generate --count 20 --prefix P --presets default,choices_on
  python tools/manage_participants.py list
  python tools/manage_participants.py remove P001

'generate' makes random passwords and saves them to data/new_participants_<time>.csv so you can
hand them out. That CSV contains passwords in plain text: delete it after you have used it.
Passwords are stored only as salted hashes, so they cannot be looked up later (re-run 'add' to reset).
"""
import argparse
import csv
import getpass
import json
import secrets
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from settings import participants as reg   # noqa: E402

ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"   # no look-alike characters (0/o, 1/l/i)


def preset_names():
    return list(json.loads((ROOT / "settings" / "presets.json").read_text(encoding="utf-8")))


def check_preset(name):
    if name not in preset_names():
        sys.exit(f"Unknown preset '{name}'. Available: {', '.join(preset_names())}")


def cmd_add(a):
    pid = reg.normalise_participant_id(a.id) or sys.exit("Invalid ID (letters, digits, - and _ only).")
    data = reg.load_registry()
    entries = data["participants"]
    existing = entries.get(pid)
    preset = a.preset or (existing or {}).get("preset", "default")
    check_preset(preset)
    if existing and a.keep_password:
        password_hash = existing["password_hash"]
    else:
        pw = getpass.getpass("Password: ")
        if len(pw) < 6:
            sys.exit("Password must be at least 6 characters.")
        if pw != getpass.getpass("Repeat password: "):
            sys.exit("Passwords do not match.")
        password_hash = reg.hash_password(pw)
    entries[pid] = {"preset": preset, "password_hash": password_hash}
    reg.save_registry(data)
    print(f"Saved participant {pid} (condition: {preset}).")


def cmd_generate(a):
    presets = [p.strip() for p in a.presets.split(",") if p.strip()]
    for p in presets:
        check_preset(p)
    data = reg.load_registry()
    entries = data["participants"]
    rows, n = [], 0
    while len(rows) < a.count:
        n += 1
        pid = f"{a.prefix.upper()}{n:03d}"
        if reg.normalise_participant_id(pid) is None:
            sys.exit("Invalid prefix (letters, digits, - and _ only).")
        if pid in entries:
            continue
        password = "".join(secrets.choice(ALPHABET) for _ in range(10))
        preset = presets[len(rows) % len(presets)]            # balanced round-robin assignment
        entries[pid] = {"preset": preset, "password_hash": reg.hash_password(password)}
        rows.append((pid, password, preset))
    reg.save_registry(data)
    out = ROOT / "data" / f"new_participants_{datetime.now():%Y%m%d_%H%M%S}.csv"
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["participant_id", "password", "preset"])
        w.writerows(rows)
    for pid, password, preset in rows:
        print(f"{pid}  {password}  {preset}")
    print(f"\nSaved to {out}\nThis file holds plain-text passwords. Delete it once you've handed them out.")


def cmd_list(_a):
    entries = reg.load_registry()["participants"]
    if not entries:
        print("No participants yet.")
    for pid, e in sorted(entries.items()):
        has_data = (ROOT / "data" / "participants" / f"{pid}.jsonl").exists()
        print(f"{pid:<20} condition: {e.get('preset', 'default'):<15} data file: {'yes' if has_data else 'no'}")


def cmd_remove(a):
    pid = reg.normalise_participant_id(a.id)
    data = reg.load_registry()
    if pid not in data["participants"]:
        sys.exit("No such participant.")
    del data["participants"][pid]
    reg.save_registry(data)
    print(f"Removed {pid}. Their data file (if any) was NOT deleted.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add"); p.add_argument("id"); p.add_argument("--preset")
    p.add_argument("--keep-password", action="store_true"); p.set_defaults(fn=cmd_add)
    p = sub.add_parser("generate"); p.add_argument("--count", type=int, required=True)
    p.add_argument("--prefix", default="P"); p.add_argument("--presets", default="default")
    p.set_defaults(fn=cmd_generate)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    p = sub.add_parser("remove"); p.add_argument("id"); p.set_defaults(fn=cmd_remove)
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
