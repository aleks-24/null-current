#!/usr/bin/env python3
"""NUL-21 fixture-driven acceptance exercise for the Tender Alert Router.

No third-party dependencies. Run with:

    python3 exercise/tender_digest.py

The script loads three synthetic TED-like procurement notices, filters them by
topic and deadline, assigns the matches to owners, records a pursue/pass/watch
decision, prints a digest, and demonstrates one excluded no-match case.
"""

import json
import os
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "fixtures"
OUTPUT = Path(os.environ.get("TENDER_DIGEST_DIR", "/tmp/opencode/tender-digest"))

# Synthetic pilot parameters: these would be owner-configured filters in a product.
IN_SCOPE_TOPICS = {"cybersecurity", "cloud hosting"}
DEADLINE_CUTOFF = date(2026, 12, 1)

# Owner routing table: first matching rule wins.
OWNER_RULES = [
    (lambda t: "cybersecurity" in t["topics"], "Alex (Security Lead)"),
    (lambda t: "cloud hosting" in t["topics"], "Sam (Platform Lead)"),
]


def load_tender(path: Path) -> dict:
    """Load a synthetic tender notice from JSON."""
    data = json.loads(path.read_text(encoding="utf-8"))
    data["deadline"] = datetime.strptime(data["deadline"], "%Y-%m-%d").date()
    data["published"] = datetime.strptime(data["published"], "%Y-%m-%d").date()
    return data


def owner_for(tender: dict) -> str | None:
    for predicate, owner in OWNER_RULES:
        if predicate(tender):
            return owner
    return None


def decide(tender: dict) -> str:
    """Synthetic decision helper: smallest rule set that exercises all three states."""
    if tender["value_eur"] <= 150_000:
        return "pursue"
    if tender["value_eur"] >= 400_000:
        return "watch"
    return "pass"


def filter_tender(tender: dict) -> tuple[bool, list[str]]:
    """Return (matches, reasons) for a topic + deadline filter."""
    reasons = []
    topic_match = bool(IN_SCOPE_TOPICS.intersection(tender["topics"]))
    deadline_ok = tender["deadline"] >= DEADLINE_CUTOFF
    if not topic_match:
        reasons.append(f"topics {tender['topics']!r} not in scope {set(IN_SCOPE_TOPICS)!r}")
    if not deadline_ok:
        reasons.append(f"deadline {tender['deadline']} is before cutoff {DEADLINE_CUTOFF}")
    return topic_match and deadline_ok, reasons


def build_digest(tenders: list[dict]) -> dict:
    matched = []
    excluded = []
    for tender in tenders:
        ok, reasons = filter_tender(tender)
        if ok:
            matched.append({
                "id": tender["id"],
                "title": tender["title"],
                "buyer": tender["buyer"],
                "value_eur": tender["value_eur"],
                "deadline": tender["deadline"].isoformat(),
                "owner": owner_for(tender),
                "decision": decide(tender),
            })
        else:
            excluded.append({
                "id": tender["id"],
                "title": tender["title"],
                "reasons": reasons,
            })
    return {
        "generated_on": date.today().isoformat(),
        "cutoff": DEADLINE_CUTOFF.isoformat(),
        "in_scope_topics": sorted(IN_SCOPE_TOPICS),
        "matched": matched,
        "excluded": excluded,
    }


def export_digest(digest: dict, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "digest.json"
    path.write_text(json.dumps(digest, indent=2) + "\n", encoding="utf-8")
    return path


def run_exercise() -> list[tuple[str, bool, object, object]]:
    checks: list[tuple[str, bool, object, object]] = []

    def expect(step: str, expected, observed):
        ok = expected == observed
        status = "PASS" if ok else "FAIL"
        checks.append((step, ok, expected, observed))
        print(f"[{status}] {step}")
        print(f"       expected: {expected!r}")
        print(f"       observed: {observed!r}")
        print()

    print("NUL-21 Tender Alert Router acceptance exercise")
    print("=" * 50)

    # Load all fixtures.
    tender_paths = sorted(FIXTURES.glob("tender-*.json"))
    tenders = [load_tender(p) for p in tender_paths]
    expect("Loaded synthetic tender notices", 3, len(tenders))

    # Build digest.
    digest = build_digest(tenders)

    # Verify filter behaviour.
    expect("Matched notices count", 2, len(digest["matched"]))
    expect("Excluded notices count", 1, len(digest["excluded"]))

    matched_ids = {m["id"] for m in digest["matched"]}
    expect(
        "Matched IDs include cybersecurity and cloud hosting",
        {"2026/S 001-000001", "2026/S 001-000002"},
        matched_ids,
    )

    excluded_id = digest["excluded"][0]["id"]
    expect("Excluded notice is furniture tender", "2026/S 001-000003", excluded_id)

    # Verify owner assignment.
    by_id = {m["id"]: m for m in digest["matched"]}
    expect(
        "Cybersecurity tender owner",
        "Alex (Security Lead)",
        by_id.get("2026/S 001-000001", {}).get("owner"),
    )
    expect(
        "Cloud hosting tender owner",
        "Sam (Platform Lead)",
        by_id.get("2026/S 001-000002", {}).get("owner"),
    )

    # Verify pursue/pass/watch decision.
    expect(
        "Cybersecurity tender decision",
        "pursue",
        by_id.get("2026/S 001-000001", {}).get("decision"),
    )
    expect(
        "Cloud hosting tender decision",
        "watch",
        by_id.get("2026/S 001-000002", {}).get("decision"),
    )

    # Export and report reproducibility.
    digest_path = export_digest(digest, OUTPUT)
    expect("Digest exported", True, digest_path.exists())

    # Print human-readable digest.
    print("-" * 50)
    print("OWNER DIGEST")
    print("-" * 50)
    print(f"Topics: {', '.join(sorted(IN_SCOPE_TOPICS))}")
    print(f"Deadline cutoff: {DEADLINE_CUTOFF}")
    print()
    for m in digest["matched"]:
        print(f"• {m['title']}")
        print(f"  ID:        {m['id']}")
        print(f"  Buyer:     {m['buyer']}")
        print(f"  Value:     EUR {m['value_eur']:,}")
        print(f"  Deadline:  {m['deadline']}")
        print(f"  Owner:     {m['owner']}")
        print(f"  Decision:  {m['decision'].upper()}")
        print()

    print("-" * 50)
    print("EXCLUDED / NO-MATCH")
    print("-" * 50)
    for e in digest["excluded"]:
        print(f"• {e['title']} ({e['id']})")
        for reason in e["reasons"]:
            print(f"  - {reason}")
        print()

    print(f"Exported digest: {digest_path}")
    print(f"Reproduce with:  python3 exercise/{Path(__file__).name}")
    print()

    return checks


if __name__ == "__main__":
    checks = run_exercise()
    passed = sum(1 for _, ok, _, _ in checks if ok)
    total = len(checks)
    print("=" * 50)
    print(f"Results: {passed}/{total} checks passed")
    if passed == total:
        print("Outcome: ACCEPT — the Tender Alert Router exercise passes.")
        sys.exit(0)
    else:
        print("Outcome: REJECT — at least one check failed.")
        sys.exit(1)
