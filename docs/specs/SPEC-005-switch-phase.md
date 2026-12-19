# SPEC-005 — `switch`: change the active session phase
RFC: none (backfill, ENG-STD-002 §4.1; V-ENG-002-01) · Status: DRAFT · Quality characteristics constrained (ENG-STD-007): functional suitability, reliability

## Contract (ENG-STD-003 §6)
Accepts    : `phasectl switch --phase PH [--quiet|-q]`.
Guarantees : Loads the CLI configuration and opens the SQLite store, then resolves the project in this order: explicit project (not exposed by `switch`), `defaults.project`, then cwd inference (longest matching configured `[projects.*].index_path`, otherwise enclosing Git repository basename). Looks up the newest session for that project whose `closed_at` is NULL. When one exists and `PH` resolves to a phase, updates that session's `closing_phase` to `PH` in SQLite and commits. No turn, graph record, or project file is written by the switch command. Exception: the shared command callback first runs a command-entry graph retry, `_retry_unsynced_graphs()`, which runs before the switch command itself and may rebuild the graph of an unsynced closed session — a graph write. On success, stdout is empty; stderr reports `Switched to PH. Budget: N tokens.` followed by `[PH] ` and the first 150 characters of the phase system prompt and `...`; `--quiet`/`-q` suppresses this confirmation. Success exits 0.
Refuses    : No project can be resolved → stderr `no project specified. Pass --project <name> or run from inside a project directory.`, exit 1. No active session is checked before the phase name → stderr `No active session. Run 'phasectl start' first.`, exit 3, even when `PH` is unknown. Only with an active session is an unknown phase checked → stderr `Phase 'PH' not found. Available phases: <comma-separated sorted phase names>`, exit 1; no session update or turn/graph write. The command-entry graph retry precedes these refusals and, when it fails, may print `warning: session graph not updated: <error>` on stderr.

## Quality measures (ENG-STD-007)
- Functional suitability: for each invariant cited below, the measure is its cited test or tests; this is evidence only when those tests pass.
- Reliability: the tested reliability properties are limited to whether the targeted session's `closing_phase` is updated on success and remains unchanged on the specified refusals, as asserted by INV-005-01, -03 and -04 tests. These tests do not measure overall state integrity or setup side effects on refusal; no crash-recovery requirement is specified.
- Performance efficiency, compatibility, interaction capability, security, maintainability, flexibility, and safety: no requirement.

## Invariants
INV-005-01 — When an active session exists for the resolved project and `PH` resolves, `switch` MUST set that session's `closing_phase` to `PH` in SQLite. Verified by: tests/test_spec005_switch.py::test_inv_005_01_02_success_persists_phase_without_turns_or_graph
INV-005-02 — The switch handler MUST NOT add or alter turns, close the session, or write a graph record. Exception: the command-entry graph retry may write a graph record before the handler runs. Verified by: tests/test_spec005_switch.py::test_inv_005_01_02_success_persists_phase_without_turns_or_graph; tests/test_spec005_switch.py::test_inv_005_02_command_entry_retry_may_write_graph
INV-005-03 — With no active session for the resolved project, `switch` MUST print the stated refusal on stderr, exit 3, and MUST NOT update a session. Verified by: tests/test_spec005_switch.py::test_inv_005_03_no_active_session_refuses_without_update; tests/test_spec005_switch.py::test_inv_005_03_closed_session_closing_phase_is_unchanged
INV-005-04 — With an unknown phase, `switch` MUST print the stated refusal and sorted available phase names on stderr, exit 1, and MUST NOT update a session. Verified by: tests/test_spec005_switch.py::test_inv_005_04_unknown_phase_refuses_with_sorted_names_without_update
INV-005-05 — A successful switch MUST print the phase name, token budget, and first 150 characters of the system prompt with an ellipsis to stderr; `--quiet`/`-q` MUST suppress that confirmation. Verified by: tests/test_spec005_switch.py::test_inv_005_05_success_confirmation_reports_phase_budget_and_prompt; tests/test_spec005_switch.py::test_inv_005_05_quiet_suppresses_success_confirmation; tests/test_spec005_switch.py::test_inv_005_05_short_quiet_suppresses_success_confirmation
INV-005-06 — With no active session, the no-active-session refusal MUST take precedence over an unknown phase, exit 3, and MUST NOT update a closed session's `closing_phase`. Verified by: tests/test_spec005_switch.py::test_switch_no_active_session_precedes_unknown_phase_without_update

## Open points
- Schema initialization or migration on refusal: the invariant tests do not assert whether either occurs.
- Command-entry graph retry before refusal: the invariant tests do not assert whether it rebuilds an unsynced closed session.
- Configuration directory and default config file: the invariant tests do not assert whether configuration loading creates either before refusal.
- The command stores the switched-to phase in the session's `closing_phase` column even though the session remains active.
