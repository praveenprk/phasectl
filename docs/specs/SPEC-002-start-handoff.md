# SPEC-002 — `start`: session handoff context
RFC: RFC-001 · Status: DRAFT · Quality characteristics constrained (ENG-STD-007): functional suitability, reliability

## Quality measures (ENG-STD-007)

- **Functional suitability** is measured against INV-002-01..14 and their cited tests, which check only the specific required `start` behavior stated by each invariant.
- **Reliability** is measured against the failure and state-preservation behavior in INV-002-09, INV-002-10, and INV-002-11, using their cited tests. This evidence does not establish reliability beyond those cases.
- **Performance efficiency**: No requirement.
- **Compatibility**: No requirement.
- **Interaction capability**: No requirement.
- **Security**: No requirement.
- **Maintainability**: No requirement.
- **Flexibility**: No requirement.
- **Safety**: No requirement.

## Contract (ENG-STD-003 §6)
Accepts    : `phasectl start [--project P] [--phase PH] [--quiet] [--no-fuse] [--seed FILE]… [--summarize]`.
Guarantees : A new session is opened, and the handoff turns below are stored in it, with no model call by default. Stdout carries the human-readable handoff, and its last line is `session opened: <session-id-8> <phase>`. Diagnostics go to stderr; `--quiet` suppresses progress lines but never warnings.
Refuses    : A session is already active for the project → stderr `Session already active for project '<P>'. Close it first.`, exit 1, nothing changed. Unknown phase → stderr `Phase '<PH>' not found. Available phases: …`, exit 1, nothing changed. Missing, unsupported or empty `--seed` file → stderr `[seed] …` line; that file is skipped and `start` continues.

Source turns and decision lines are as defined in SPEC-001. The **prior session** is the most recently closed session of the project.

The **live git block** is three lines and more, all computed from git at invocation:

```
CURRENT_GIT_STATE: branch=<b> dirty=<True|False> dirty_count=<n> head=<short-sha>
CURRENT_GIT_HEAD: <short-sha> <subject>
CURRENT_GIT_CHANGES (git status --porcelain, verbatim):
<porcelain line>
…
```

Any value git cannot supply prints `unavailable` (`CURRENT_GIT_HEAD: unavailable`, `CURRENT_GIT_CHANGES: unavailable`). A clean tree prints `CURRENT_GIT_CHANGES: none`. At most 50 porcelain lines are listed; beyond that the block ends with `… (<k> more; run git status)`.

The block ends with a **history conflict line** when the historical context sent with it (the `prior_decisions`, `prior_turns`, `agent_context` and, when included, `prior_session` turns) names a local branch other than the live one:

```
HISTORY_VS_LIVE: historical context mentions branch <b1>[, <b2>…]; the live branch is <live>.
```

A branch is "named" when its full name appears as a token (not inside a longer path or word). Local branches come from `git for-each-ref refs/heads`. Names that are a single plain word (letters only, e.g. `main`, `dev`) are not matched, so ordinary prose does not trigger the line. No conflict, or branches unavailable → no line.

## Stored handoff turns (role `system`, in this order)

| Origin | When | Content |
|--------|------|---------|
| `prior_session` | prior session exists | Unchanged from current behaviour: the prior snapshot and its last uncompressed turns. Excluded from `chat` by default (SPEC-003). |
| `prior_decisions` | always | `PRIOR_DECISIONS (historical record, verbatim from session <id-8> turns; not verified against the current repository):` followed by `- <decision line>` for each decision line of the prior session's source turns. Lines from conversation turns are tagged `[<role>]`, and carried lines are copied as they stand. |
| `prior_turns` | always | `PRIOR_LAST_TURNS (historical, verbatim from session <id-8>; not verified against the current repository):` followed by the prior session's last two conversation turns as `[<role>]: <content>`. |
| `agent_context` | phase `orient`, no `--no-fuse`, transcript found | `AGENT_CONTEXT (external, verbatim excerpt of <path>: last messages, each cut to 1200 chars, at most 4000 chars; not verified):` followed by the excerpt. |
| `seed` | each usable `--seed` file | `SEED <basename> (supplied, verbatim; not verified):` followed by the file text. If the file exceeds 200 KB, the header adds `; TRUNCATED to first 200KB`. |
| `resume` | `--summarize`, phase `orient`, no `--no-fuse`, model call succeeds | The model resume synthesis (existing `resume.build_resume_block`). |
| `seed_gist` | `--summarize`, per usable seed file, model call succeeds | The model gist of that file. |

Explicit empty states: no prior session → `PRIOR_DECISIONS: unavailable (no closed session for this project)` and `PRIOR_LAST_TURNS: unavailable (no closed session for this project)`. Prior session without decision lines → `PRIOR_DECISIONS: none recorded in session <id-8>`. Prior session without conversation turns → `PRIOR_LAST_TURNS: none recorded in session <id-8>`.

## Stdout, in order
1. Phase `orient` without `--no-fuse`: the live git block (DECISION-005).
2. The `prior_decisions` content.
3. The `prior_turns` content.
4. If an `agent_context` turn was stored: `AGENT_CONTEXT: <n> chars from <path>` (one line; the excerpt itself is not printed).
5. With a `resume` turn: `[MODEL-DERIVED RESUME (non-authoritative)]` and the synthesis.
6. `session opened: <session-id-8> <phase>`.

## Invariants
INV-002-01 — `start` without `--summarize` MUST NOT call any model, with or without `--seed`. Verified by: tests/test_spec002_start.py::test_inv_002_01_no_model_call_by_default, tests/test_prior_decisions_v0.py::test_start_stores_and_prints_prior_decisions
INV-002-02 — Every successful `start` MUST store exactly one `prior_decisions` turn and print its content. Its lines MUST be the prior session's decision lines (SPEC-001 rules: verbatim, untruncated, first-occurrence order, deduplicated), or the explicit empty state. Verified by: tests/test_spec002_start.py::test_inv_002_02_prior_decisions_from_source_turns, tests/test_prior_decisions_v0.py::test_block_carries_verbatim_decision_lines_only, tests/test_prior_decisions_v0.py::test_block_deduplicates_lines_and_keeps_first_occurrence_order, tests/test_prior_decisions_v0.py::test_block_is_explicit_when_nothing_to_carry, tests/test_prior_decisions_v0.py::test_start_stores_and_prints_prior_decisions, tests/test_prior_decisions_v0.py::test_start_without_history_stores_explicit_unavailable
INV-002-03 — `prior_decisions` MUST NOT be derived from the prior session's `final_summary`. Verified by: tests/test_spec002_start.py::test_inv_002_03_prior_decisions_ignore_model_summary
INV-002-04 — Decisions MUST carry across chained sessions: a decision line from session 1 appears in session 3's `prior_decisions` even if session 2 never mentions it. Verified by: tests/test_spec002_start.py::test_inv_002_04_decisions_chain_across_sessions, tests/test_prior_decisions_v0.py::test_close_carries_decisions_into_next_snapshot
INV-002-05 — Every successful `start` MUST store exactly one `prior_turns` turn holding the prior session's last two conversation turns verbatim, or the explicit empty state. Verified by: tests/test_spec002_start.py::test_inv_002_05_prior_turns_verbatim
INV-002-06 — In phase `orient` without `--no-fuse`, a found coding-agent transcript MUST be stored as one `agent_context` turn whose header states the source path and the caps applied. With `--no-fuse` or another phase, none is stored. Verified by: tests/test_spec002_start.py::test_inv_002_06_agent_context_verbatim_excerpt
INV-002-07 — Each usable `--seed` file MUST be stored verbatim as a `seed` turn. A file over 200 KB MUST be marked truncated in the stored text. Verified by: tests/test_spec002_start.py::test_inv_002_07_seed_verbatim
INV-002-08 — With `--summarize`, each model step MUST print `warning: <step> may cause signal loss due to compression` on stderr (`<step>` is `resume synthesis` or `seed gist`, even under `--quiet`). Model output MUST be stored only as `resume` / `seed_gist` turns in addition to the turns of INV-002-02..07, which MUST be unchanged. Verified by: tests/test_spec002_start.py::test_inv_002_08_summarize_adds_labelled_turns_and_warns, tests/test_integrated_boundary_v0.py::test_integrated_boundary_scenario_a_fresh_observation_defeats_stale_history
INV-002-09 — With `--summarize`, a failed model step MUST NOT stop `start`. The step's failure is reported on stderr and no turn is stored for it. Verified by: tests/test_spec002_start.py::test_inv_002_09_summarize_failure_is_reported_not_stored
INV-002-10 — `CURRENT_GIT_STATE` MUST come from live git and print `unavailable` for any field git cannot supply, never a substitute value (DECISION-005, backfill). Verified by: tests/test_context_boundary_v0.py::test_start_unavailable_working_tree_status_displays_unavailable, tests/test_context_boundary_v0.py::test_start_preserves_git_state_when_resume_synthesis_fails, tests/test_integrated_boundary_v0.py::test_integrated_boundary_scenario_a_fresh_observation_defeats_stale_history
INV-002-12 — The live git block MUST name HEAD's subject and every changed path as git reports it (up to 50 lines, then an explicit count of the rest). None of it may come from stored history. Verified by: tests/test_spec002_start.py::test_inv_002_12_live_git_block_names_head_and_changes
INV-002-13 — When the historical turns stored by `start` name a local branch other than the live one, the live git block MUST end with the history conflict line, listing those branches in first-mention order. Otherwise the line MUST be absent. Verified by: tests/test_spec002_start.py::test_inv_002_13_history_conflict_line
INV-002-11 — The refusals in the contract MUST exit 1 and change nothing. Verified by: tests/test_spec002_start.py::test_inv_002_11_refusals
INV-002-14 — Resume synthesis MUST NOT replace the separately returned authoritative live git state, which MUST retain the current branch and, when available, the last commit hash. Verified by: tests/test_resume_grounding.py::test_resume_block_grounds_current_branch_in_live_git, tests/test_resume_grounding.py::test_resume_block_separates_authoritative_git_state_from_synthesis

## Out of scope
- Legacy sessions closed before SPEC-001: their stored turns are used as they are. A legacy `prior_decisions` turn uses the PR #11 format, and its lines are carried as they stand.
- How a model reads or labels these turns (Experiment 002: small models can mislabel provenance).
- The provider's context window (SPEC-003 out of scope).
