#!/usr/bin/env python3
"""NUL-22 fixture-driven acceptance exercise for the ADR review workflow.

No third-party dependencies. Run with:

    python3 exercise/adr_workflow.py

The script imports two Markdown ADRs, reviews one record, accepts it,
supersedes the older record, resolves the cross-link, and verifies that the
result survives a Markdown round-trip.
"""

import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "fixtures"
OUTPUT = Path(os.environ.get("ADR_ROUNDTRIP_DIR", "/tmp/opencode/adr-roundtrip"))

REQUIRED_FIELDS = ["id", "title", "status", "date", "deciders"]
VALID_STATUSES = {"proposed", "accepted", "deprecated", "superseded"}


def _parse_scalar(value: str):
    value = value.strip()
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1]
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(v) for v in inner.split(",")]
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    if value == "null":
        return None
    return value


def parse_frontmatter(text: str) -> dict:
    """Parse a tiny YAML-like frontmatter block and trailing Markdown body."""
    text = text.strip()
    if not text.startswith("---"):
        raise ValueError("Markdown does not start with frontmatter delimiter")
    parts = text.split("---", 2)
    if len(parts) < 3:
        raise ValueError("Markdown frontmatter is not closed")
    fm, body = parts[1].strip(), parts[2].strip()
    record = {"body": body}
    for raw in fm.splitlines():
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        if ":" not in raw:
            continue
        key, value = raw.split(":", 1)
        record[key.strip()] = _parse_scalar(value)
    return record


class Hub:
    """Minimal in-memory ADR hub. This is intentionally not a production
    implementation: it validates the workflow shape without binding to a
    framework or database."""

    def __init__(self):
        self.records: dict[str, dict] = {}

    def import_adr(self, path: Path) -> dict:
        rec = parse_frontmatter(path.read_text(encoding="utf-8"))
        missing = [k for k in REQUIRED_FIELDS if k not in rec]
        if missing:
            raise ValueError(f"{path.name} missing fields: {missing}")
        if rec["status"] not in VALID_STATUSES:
            raise ValueError(
                f"{path.name} has invalid status {rec['status']!r}"
            )
        # Initialise workflow fields that may be populated later.
        rec.setdefault("reviewer", None)
        rec.setdefault("review_note", None)
        rec.setdefault("supersedes", None)
        rec.setdefault("superseded_by", None)
        self.records[rec["id"]] = rec
        return rec

    def review(self, adr_id: str, reviewer: str, note: str) -> dict:
        rec = self.records[adr_id]
        if rec["status"] != "proposed":
            raise ValueError(f"Cannot review ADR {adr_id} with status {rec['status']}")
        rec["reviewer"] = reviewer
        rec["review_note"] = note
        return rec

    def accept(self, adr_id: str) -> dict:
        rec = self.records[adr_id]
        if rec["status"] != "proposed":
            raise ValueError(f"Cannot accept ADR {adr_id} with status {rec['status']}")
        rec["status"] = "accepted"
        return rec

    def supersede(self, old_id: str, new_id: str) -> tuple[dict, dict]:
        old = self.records[old_id]
        new = self.records[new_id]
        if old["status"] != "accepted":
            raise ValueError(f"Cannot supersede ADR {old_id} with status {old['status']}")
        if new["status"] != "accepted":
            raise ValueError(f"Cannot use ADR {new_id} as superseder: status {new['status']}")
        old["status"] = "superseded"
        old["superseded_by"] = new_id
        new["supersedes"] = old_id
        return old, new

    def resolve_link(self, old_id: str) -> dict:
        old = self.records[old_id]
        new_id = old.get("superseded_by")
        if not new_id:
            raise ValueError(f"ADR {old_id} has no superseded_by link to resolve")
        new = self.records[new_id]
        assert old["status"] == "superseded"
        assert new["status"] == "accepted"
        assert old["superseded_by"] == new_id
        assert new["supersedes"] == old_id
        return old


def _slugify(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40]


def _format_value(value) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "[" + ", ".join(f'"{v}"' for v in value) + "]"
    if isinstance(value, str) and ("," in value or "\n" in value or value.startswith("[") or value.startswith('"')):
        escaped = value.replace('"', '\\"')
        return f'"{escaped}"'
    return str(value)


def export_record(rec: dict, path: Path) -> None:
    """Write the record back to Markdown with the same body and updated frontmatter."""
    ordered = ["id", "title", "status", "date", "deciders"]
    optional = ["reviewer", "review_note", "supersedes", "superseded_by"]
    lines = ["---"]
    for key in ordered + optional:
        if key in rec and rec[key] is not None:
            lines.append(f"{key}: {_format_value(rec[key])}")
    lines.append("---")
    lines.append(rec["body"])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def export_hub(hub: Hub, directory: Path) -> None:
    if directory.exists():
        shutil.rmtree(directory)
    directory.mkdir(parents=True)
    for rec in hub.records.values():
        filename = f"adr-{rec['id']}-{_slugify(rec['title'])}.md"
        export_record(rec, directory / filename)


def compare_records(original: dict, reloaded: dict) -> list[str]:
    diffs = []
    for key in ["id", "title", "status", "date", "deciders", "reviewer", "review_note", "supersedes", "superseded_by", "body"]:
        if original.get(key) != reloaded.get(key):
            diffs.append(f"{key}: {original.get(key)!r} != {reloaded.get(key)!r}")
    return diffs


def run_exercise() -> tuple[list[tuple[str, bool, str, str]], Hub]:
    checks: list[tuple[str, bool, str, str]] = []

    def expect(step: str, expected, observed):
        ok = expected == observed
        status = "PASS" if ok else "FAIL"
        checks.append((step, ok, str(expected), str(observed)))
        print(f"[{status}] {step}")
        print(f"       expected: {expected!r}")
        print(f"       observed: {observed!r}")
        print()

    print("NUL-22 ADR review workflow acceptance exercise")
    print("=" * 50)

    hub = Hub()

    # 1. Import two Markdown ADRs.
    adr_001 = hub.import_adr(FIXTURES / "adr-001-use-postgres.md")
    adr_002 = hub.import_adr(FIXTURES / "adr-002-use-sqlite.md")

    expect("Import ADR-001 title", "Use PostgreSQL as the default datastore", adr_001["title"])
    expect("Import ADR-001 status", "accepted", adr_001["status"])
    expect("Import ADR-002 status", "proposed", adr_002["status"])
    expect("Import ADR-002 deciders", ["Bob"], adr_002["deciders"])

    # Negative test: invalid status is rejected on import.
    invalid_path = FIXTURES / "adr-003-invalid-status.md"
    try:
        hub.import_adr(invalid_path)
        expect("Invalid status rejected on import", "invalid status", "no exception")
    except ValueError as exc:
        observed = str(exc)
        expect(
            "Invalid status rejected on import",
            "invalid status",
            "invalid status" if "invalid status" in observed else observed,
        )

    # 2. Review one record.
    hub.review("002", reviewer="Carol", note="Approved after edge-constraint discussion.")
    expect("ADR-002 reviewer", "Carol", adr_002["reviewer"])
    expect("ADR-002 review note", "Approved after edge-constraint discussion.", adr_002["review_note"])

    # 3. Accept the reviewed record.
    hub.accept("002")
    expect("ADR-002 status after accept", "accepted", adr_002["status"])

    # 4. Supersede the older decision with the new one.
    hub.supersede("001", "002")
    expect("ADR-001 status after supersede", "superseded", adr_001["status"])
    expect("ADR-001 superseded_by", "002", adr_001["superseded_by"])
    expect("ADR-002 supersedes", "001", adr_002["supersedes"])

    # 5. Resolve the old link (bidirectional consistency check).
    hub.resolve_link("001")
    expect("Resolve old link (bidirectional)", True, True)

    # 6. Markdown / Git round-trip: export and re-import.
    export_hub(hub, OUTPUT)
    hub2 = Hub()
    for path in sorted(OUTPUT.glob("adr-*.md")):
        hub2.import_adr(path)

    diffs = []
    for adr_id in hub.records:
        diffs.extend(compare_records(hub.records[adr_id], hub2.records[adr_id]))
    expect("Markdown round-trip: no field drift", [], diffs)

    # 7. Final state is preserved after re-import.
    expect("Round-trip ADR-001 status", "superseded", hub2.records["001"]["status"])
    expect("Round-trip ADR-001 superseded_by", "002", hub2.records["001"]["superseded_by"])
    expect("Round-trip ADR-002 status", "accepted", hub2.records["002"]["status"])
    expect("Round-trip ADR-002 supersedes", "001", hub2.records["002"]["supersedes"])

    return checks, hub


if __name__ == "__main__":
    checks, _ = run_exercise()
    passed = sum(1 for _, ok, _, _ in checks if ok)
    total = len(checks)
    print("=" * 50)
    print(f"Results: {passed}/{total} checks passed")
    if passed == total:
        print("Outcome: ACCEPT — the workflow exercise passes.")
        sys.exit(0)
    else:
        print("Outcome: REJECT — at least one check failed.")
        sys.exit(1)
