#!/usr/bin/env python3
"""NUL-23 fixture-first pilot: metadata-only agent decision log.

A hash chain over synthetic, metadata-only decision events. No prompts,
credentials, or real run data are recorded. Run: python3 decision_log.py
"""

import hashlib
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ALLOWED_FIELDS = {
    "ts", "run_id", "agent", "issue", "decision", "outcome",
    "tokens_in", "tokens_out", "model",
}
FORBIDDEN_FIELDS = {"prompt", "raw_output", "credentials", "secret"}

GENESIS = "0" * 64


def canonical(event: dict) -> str:
    return json.dumps(event, sort_keys=True, separators=(",", ":"))


def digest(event: dict, prev_hash: str) -> str:
    return hashlib.sha256((prev_hash + canonical(event)).encode()).hexdigest()


def validate_event(event: dict) -> str | None:
    bad = (set(event) & FORBIDDEN_FIELDS) | (set(event) - ALLOWED_FIELDS)
    if bad:
        return f"rejected: fields {sorted(bad)} violate metadata-only policy"
    for required in ("ts", "run_id", "decision", "outcome"):
        if required not in event:
            return f"rejected: missing required field {required!r}"
    return None


def append(path: Path, event: dict) -> str:
    event["ts"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    reason = validate_event(event)
    if reason:
        return reason
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    prev = json.loads(lines[-1])["hash"] if lines else GENESIS
    event["prev_hash"] = prev
    entry = {"event": event, "hash": digest(event, prev)}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, sort_keys=True, separators=(",", ":")) + "\n")
    return f"appended {event['run_id']} -> {entry['hash'][:12]}"


def verify(path: Path) -> bool:
    prev = GENESIS
    for line in path.read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        if entry["hash"] != digest(entry["event"], prev):
            return False
        if entry["event"].get("prev_hash") != prev:
            return False
        prev = entry["hash"]
    return True


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "decision-log.jsonl"

        # Two synthetic events with fictional metadata only.
        e1 = {
            "run_id": "SYN-0001", "agent": "CEO", "issue": "NUL-23",
            "decision": "run fixture-first pilot", "outcome": "succeeded",
            "tokens_in": 0, "tokens_out": 0, "model": "synthetic-fixture",
        }
        e2 = {
            "run_id": "SYN-0002", "agent": "CEO", "issue": "NUL-23",
            "decision": "verify chain integrity", "outcome": "succeeded",
            "tokens_in": 0, "tokens_out": 0, "model": "synthetic-fixture",
        }
        print(append(log, e1))
        print(append(log, e2))

        # A prompt field must be rejected.
        print(append(log, {"run_id": "SYN-0003", "prompt": "LEAK", "decision": "x", "outcome": "y"}))

        # Clean chain verifies.
        print("verify clean chain:", verify(log))

        # Tamper with one field in the first event.
        lines = log.read_text(encoding="utf-8").splitlines()
        first = json.loads(lines[0])
        first["event"]["outcome"] = "fabricated"
        lines[0] = json.dumps(first, sort_keys=True, separators=(",", ":"))
        log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("verify tampered chain:", verify(log))

        # One line on the trust boundary.
        print(
            "A locally recomputed chain only detects independent tampering;"
            " an external trusted checkpoint (anchor) is needed to expose rewrites."
        )


if __name__ == "__main__":
    main()
