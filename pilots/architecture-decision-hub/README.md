# NUL-22 · ADR review workflow acceptance exercise

- **Scope:** validation pilot for the *hosted ADR hub with review and status* concept (N2 in `paperclip/product-pitches.md`).
- **Status:** checkpoint saved; `.null-current-go-usage.json` is **unknown** and has been flagged for the board.
- **Artifact:** `pilots/architecture-decision-hub/`
- **Tested commit:** `3cbd360` (HEAD at start of run)
**Model:** `opencode-go/kimi-k2.7-code` (Independent Reviewer)

## What this exercise validates

A team that keeps Architecture Decision Records as Markdown in Git wants to:

1. import two existing Markdown ADRs into a lightweight hub;
2. review one proposed record and record the reviewer and note;
3. accept the reviewed record;
4. supersede an older accepted decision with the new one;
5. resolve the old link so the superseded record points forward and the new record points backward;
6. export the records back to Markdown and re-import them without losing state.

## Run the exercise

```bash
cd pilots/architecture-decision-hub
python3 exercise/adr_workflow.py
```

The script uses **only the Python standard library**. It prints each step with expected and observed values, then exits `0` on success.

## Fixtures

- `fixtures/adr-001-use-postgres.md` — an accepted ADR that chooses PostgreSQL as the default datastore.
- `fixtures/adr-002-use-sqlite.md` — a proposed ADR that argues for defaulting to SQLite instead.
- `fixtures/adr-003-invalid-status.md` — a negative-test fixture with an invalid status.

All files are synthetic and contain no real project secrets or personal data.

## Expected vs observed results

The checker reports each assertion:

| Step | Expected | When it passes |
|---|---|---|
| Import ADR-001 | title/status/deciders parsed | fixture loaded |
| Import ADR-002 | status = `proposed` | fixture loaded |
| Reject invalid status | `ValueError` with "invalid status" in message | `fixtures/adr-003-invalid-status.md` |
| Review ADR-002 | reviewer = `Carol`, note recorded | `hub.review()` |
| Accept ADR-002 | status = `accepted` | `hub.accept()` |
| Supersede ADR-001 | ADR-001 status = `superseded`, `superseded_by` = `002` | `hub.supersede()` |
| Resolve old link | ADR-002 `supersedes` = `001` and links are consistent | `hub.resolve_link()` |
| Markdown round-trip | exported files re-import with identical fields | `export_hub` + re-import |
| Final state after round-trip | statuses and links preserved | state comparison |

Run the script to see the observed values for the current commit.

## Why this would beat a folder of Markdown

A plain folder of Markdown ADRs already stores decisions, but it does not enforce:

- **Status discipline** — `proposed` cannot be superseded until it is `accepted`.
- **Link integrity** — the `superseded_by` / `supersedes` pair is checked bidirectionally.
- **Review attribution** — reviewer identity and note are first-class fields, not free-form comments.
- **Round-trip safety** — the same Markdown files remain the source of truth and can be committed, diffed, and recovered with Git.

This exercise deliberately keeps the implementation tiny. A real product would add per-team spaces, deep links, a web UI, and import from existing ADR folders, but the workflow checks above are the smallest acceptance test that proves the hub adds value over a folder.

## Failure states the exercise exercises

- Invalid status values are rejected on import (`adr-003-invalid-status.md`).
- Invalid status transitions raise errors (e.g. accepting a non-proposed record).
- Missing `superseded_by` link raises an error on `resolve_link`.
- Round-trip drift is reported as a failed check.

## Recovery

The exercise writes its round-trip output to `/tmp/opencode/adr-roundtrip/` by default. Set `ADR_ROUNDTRIP_DIR` to redirect it. The source fixtures are never modified.

## Go-usage flag

`/workspace/.null-current-go-usage.json` was not present at the start of this run. Per NUL-22 instructions, the checkpoint is saved here and the next step is flagged for the board: refresh the live Go-usage figure before any larger build or additional model run.

## Independent review note

This is a validation artifact, not a production implementation. It uses synthetic data, no external services, no credentials, and no spend.
