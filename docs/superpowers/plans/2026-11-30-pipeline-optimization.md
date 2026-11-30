# Pipeline optimization — fewer agent turns, fewer validation retries

Source: performance review conversation, 2026-11-30. Approved by the owner.
Goal: cut wall-clock time of a run without touching the "scripts compute every
number" design. HTML input stays; no MarkItDown, no LLM reading the raw report.

## Task 1 — one command for parse + classify + analyze

Add `scripts/pipeline.py`: in-process chain of `parse_awr.run()` (extracted
from `parse_awr.main`), `classify_sql.main`, `analyze.main`. Same flags and
exit codes as today (2 = not AWR, 3 = text AWR). Prints the run folder.
SKILL.md steps 1-3 collapse into one step; README "Running the scripts
directly" updated. `test_skill_md.py` must stay green (all script names still
named in SKILL.md).

Tests: `tests/test_pipeline.py` — exit codes 2/3 on synthetic bad input;
happy path on a synthetic minimal AWR HTML page (no real sample needed):
run folder printed, `awr.json` + `findings.json` (+ `interp_brief.json`
after Task 3) written, exit 0.

## Task 2 — validator lists the allowed numbers on failure

`validate_findings.py`: when a prose number is rejected, append the finding's
evidence values (and for the executive summary, all findings' evidence
values), capped, e.g. `number 21.4 not found in the report data (allowed:
evidence values 587, 14.2, ... or any value exactly as in awr.json)`. Goal:
the agent fixes its prose in one pass instead of re-reading everything.

Tests: sample-free — build a minimal awr.json/findings.json/
interpretation.json in tmp_path, fabricate `21.4`, assert the error names
both `21.4` and the real evidence value.

## Task 3 — slim interpretation input

`analyze.py` gains `brief(doc)` and writes `RUN/interp_brief.json` next to
`findings.json`: top-level `load`, `notes`, `sql_summary`, `diff`; per
finding `id, domain, subject, title, severity, confidence, triggered_by,
evidence, severity_adjustments` plus verify entries as
`{id, title, available}` only. Drops `fallback` prose, verify SQL text,
`params`, `license` — the token hog for the interpretation step. SKILL.md
step "Read RUN/findings.json" becomes `interp_brief.json`; render/validate
keep reading `findings.json`.

Tests: unit test of `brief()` (no fallback key, compact verify entries);
pipeline happy-path test asserts the file is written.

## Task 4 — lxml

No code change: both requirements.txt files already list lxml and
`parse_awr.py` already records the fallback in `meta.parser`. Verify only.

## Constraints

- Every existing test stays green (sample-based ones skip locally).
- No behavior change to severities, thresholds, validation rules or output
  formats of render/validate — only the additions above.
