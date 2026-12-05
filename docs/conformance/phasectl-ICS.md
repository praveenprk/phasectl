# phasectl — Implementation Conformance Statement (ICS)

This is the only place for phasectl's conformance status. Normative documents
state none (eng-principles ENG-STD-006). Vocabulary:
`conformant` / `partial` / `not yet` / `n/a`. No `conformant` without evidence.

Date of last update: 2026-11-29
Baseline: origin/main 8133191. `python -m pytest`: 91 passed (Python 3.13, 2026-11-29).

## phasectl SPECs

SPEC-001 (`close`), SPEC-002 (`start`), SPEC-003 (`chat`), SPEC-004 (`status`),
SPEC-005 (`switch`), and SPEC-006 (`check`) are DRAFT. SPEC-001..003 are under
RFC-001 and DECISION-006; SPEC-004..006 are backfills under V-ENG-002-01 with
no RFC. Per-invariant rows start here once a SPEC is closed.

## eng-principles standards

| Standard | Status | Evidence | Open violations |
|----------|--------|----------|-----------------|
| ENG-STD-001 Language & IDs | not assessed | Why: adoption (DECISION-001) assessed gates, change control and registers first; nobody has read the governed documents against this standard yet. Assessing needs: §1 — RFC 2119 keywords and no implementation status in RFC-001 and SPEC-001..003; §2 — no reused or renumbered IDs across DECISIONS, VIOLATIONS and SPEC INV ids; §3 — ISO 8601 dates in the registers, SemVer and major 0 for tag v0.1.0 | — |
| ENG-STD-002 Lifecycle gates | partial | docs/rfc/RFC-001 and docs/specs/SPEC-001..003, then failing tests (1d628fd) before code (abd0ad5). SPEC-004..006 are DRAFT backfills for `status`, `switch` and `check`; they say `RFC: none`. Focused tests cover INV-004-02, INV-004-03, INV-004-07, INV-004-08 and INV-004-09 (`tests/test_spec004_status.py`; INV-004-08 checks SQLite rows and stubs the graph writer), and INV-006-01 (`tests/test_spec006_check.py` guards provider construction and graph writes). Field-test-only invariants: INV-004-01, INV-004-04, INV-004-05 and INV-004-06 | V-ENG-002-01 |
| ENG-STD-003 Design | partial | §0.3: README "progress to stderr … stdout stays clean for piping". §5 D: `LLMProvider` ABC (DECISION-004). §0.2/0.8: indexer is a plain binary contract (DECISION-003). §0.5 exit codes and §0.6 smallest substrate not assessed. Why: no inventory of exit paths or substrate declarations has been made. Assessing needs: §0.5 — every non-zero exit in src/phasectl and scripts/field-test.sh checked against docs/phasectl.1 EXIT CODES; §0.6 — each tool (phasectl CLI, indexer binary, field-test.sh) states its smallest environment (pyproject declares only Python >=3.11) | — |
| ENG-STD-004 Construction | partial | §3.1: CONTRIBUTING "why-only comments". §7.1: "no new dependencies without a strong reason". §6.1: ruff 0.17.5 pinned (pyproject.toml), run in CI with pytest and the hook tests (.github/workflows/ci.yml), required by the ruleset (V-ENG-004-02 resolved). §0, §6.1 shell: shellcheck and shfmt pinned, run on scripts/field-test.sh by CI job `shell-lint` (V-ENG-004-03 resolved; not yet a required check). Languages under §6.1: Python, shell. scripts/hooks/ is vendored (eng-principles 74e7e76); its lint and format belong upstream. Graph failures warn on stderr (#31); closed sessions whose graph is not synced are retried by every command, and `graph --rebuild [SESSION]` reconciles on demand from SQLite (#63; tests/test_q004_graph_synced.py). V-ENG-004-01 is resolved | — |
| ENG-STD-005 Change control | conformant | Ruleset `main-branch-integrity` and branch protection on main: PR required, linear history, no force push or deletion, required check `commit-check / check`, eng-principles' shared check on GitHub (ENG-STD-005 §1.5, ENG-DEC-009). scripts/hooks/ (commit-msg, pre-push, check-pr) vendored at eng-principles 74e7e76; scripts/hooks/test passes. AGENTS.md. b3a2376 stays unanchored (V-ENG-005-02, resolved forward only) | — |
| ENG-STD-006 Registers | conformant | docs/DECISIONS.md, docs/VIOLATIONS.md, this file | — |
| ENG-STD-007 Quality model | not assessed | Why: SPEC-001..003 are DRAFT and no release review record for v0.1.0 has been read against §2. Assessing needs: §1.1 — check whether each SPEC names the ISO/IEC 25010 characteristics it constrains; §2.1 — find or write the governor's release review for v0.1.0. §3 is n/a (no hardware) | — |
| ENG-STD-008 Contributor readiness | partial | Checks run by the eng-principles audit (audit/audit.py, kind `python`). Each failing check is a V-ENG-008-NN entry in docs/VIOLATIONS.md, which holds its status. `about`, `signed` and `releases` are repository settings or release tags for the governor | see docs/VIOLATIONS.md |
