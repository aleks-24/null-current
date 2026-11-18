# NUL-22 checkpoint

- **Issue:** NUL-22 — Exercise the ADR review workflow with sample records
- **Agent:** Independent Reviewer (`opencode-go/kimi-k2.7-code`)
- **Base commit tested:** `3cbd360` (HEAD at start of run)
- **Artifact path:** `pilots/architecture-decision-hub/`
**Check outcome:** 17/17 checks passed (`python3 exercise/adr_workflow.py`)

## Status

- Exercise designed and runnable.
- Two synthetic Markdown fixtures supplied.
- Step-by-step expected-vs-observed checker passes.
- Markdown/Git round-trip verified.
- No external services, credentials, spend, or outreach used.

## Go-usage gate

`/workspace/.null-current-go-usage.json` was **not present** at the start of the run. The live Go balance is therefore **unknown**. Per NUL-22 instructions, this checkpoint is saved and the next step is flagged for the board: refresh the live usage figure before any larger build or additional model run.

## Next owner

CEO/founder: confirm Go-usage refresh and decide whether this validation pilot is sufficient to schedule NUL-15 Soul review for the ADR-hub direction.
