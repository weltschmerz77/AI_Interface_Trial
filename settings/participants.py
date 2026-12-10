"""
PARTICIPANT REGISTRY: who may log in, their password, and their condition.
Passwords are never stored: only a salted hash (PBKDF2-SHA256). Use
tools/manage_participants.py to add people; do not edit participants.json by hand.
This file does not need Streamlit, so the command-line tool can import it.
"""
from __future__ import annotations
import hashlib
import hmac
import json
import os
import re
from pathlib import Path

PARTICIPANT_FILE = Path(__file__).parent / "participants.json"
_ITERATIONS = 200_000
_ID_PATTERN = re.compile(r"^[A-Z0-9_-]{1,40}$")


def normalise_participant_id(raw):
    """Trim + upper-case, then accept only letters, digits, '-' and '_' (max 40).
    Also blocks path tricks such as '../x'. Returns None if invalid."""
    pid = (raw or "").strip().upper()
    return pid if _ID_PATTERN.match(pid) else None


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return f"pbkdf2_sha256${_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _algo, iterations, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                     bytes.fromhex(salt_hex), int(iterations))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


_DUMMY_HASH = hash_password("not-a-real-password")


def load_registry() -> dict:
    try:
        data = json.loads(PARTICIPANT_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        data = {}
    data.setdefault("participants", {})
    return data


def save_registry(data: dict):
    PARTICIPANT_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def authenticate(pid: str, password: str) -> bool:
    """True only if the ID is registered AND the password matches.
    A hash is always computed, so unknown IDs take as long as known ones."""
    entry = load_registry()["participants"].get(pid)
    ok = verify_password(password, entry["password_hash"] if entry else _DUMMY_HASH)
    return bool(entry) and ok


def preset_for(pid: str, presets: dict) -> str:
    """The condition (preset) this participant is assigned to."""
    name = load_registry()["participants"].get(pid, {}).get("preset", "default")
    if name not in presets:
        raise ValueError(f"Participant {pid} is assigned unknown preset '{name}'")
    return name
