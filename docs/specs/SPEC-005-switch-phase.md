# SPEC-005 — `switch`: change the active session phase
RFC: none (backfill, ENG-STD-002 §4.1; V-ENG-002-01) · Status: DRAFT · Quality characteristics constrained (ENG-STD-007): functional suitability, reliability

## Contract (ENG-STD-003 §6)
Accepts    : `phasectl switch --phase PH [--quiet|-q]`.
Guarantees : Loads the CLI configuration and opens the SQLite store, then resolves the project using the configured default or current working directory. Looks up the newest session for that project whose `closed_at` is NULL. When one exists and `PH` resolves to a phase, updates that session's `closing_phase` to `PH` in SQLite and commits. No turn, graph record, or project file is written by the switch command. On success, stdout is empty; stderr reports `Switched to PH. Budget: N tokens.` followed by `[PH] ` and the first 150 characters of the phase system prompt and `...`; `--quiet`/`-q` suppresses this confirmation. Success exits 0.
Refuses    : No active session → stderr `No active session. Run 'phasectl start' first.`, exit 3; no session update or turn/graph write. Unknown phase → stderr `Phase 'PH' not found. Available phases: <comma-separated sorted phase names>`, exit 1; no session update or turn/graph write.

## Invariants
INV-005-01 — When an active session exists for the resolved project and `PH` resolves, `switch` MUST set that session's `closing_phase` to `PH` in SQLite. Verified by: tests/field/test_field_runner.py::test_field_runner
INV-005-02 — Switching phase MUST NOT add or alter turns, close the session, or write a graph record. Verified by: none (gap)
INV-005-03 — With no active session for the resolved project, `switch` MUST print the stated refusal on stderr, exit 3, and MUST NOT update a session. Verified by: none (gap)
INV-005-04 — With an unknown phase, `switch` MUST print the stated refusal and sorted available phase names on stderr, exit 1, and MUST NOT update a session. Verified by: none (gap)
INV-005-05 — A successful switch MUST print the phase name, token budget, and first 150 characters of the system prompt with an ellipsis to stderr; `--quiet`/`-q` MUST suppress that confirmation. Verified by: none (gap)

## Open points
- Opening the SQLite store initializes or migrates its schema before the command determines whether a session is active or the phase name is valid; those setup writes can occur on refusal.
- The command stores the switched-to phase in the session's `closing_phase` column even though the session remains active.
- Configuration loading can create the config directory and default config file before either refusal.
