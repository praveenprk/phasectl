# SPEC-004 — `status`: report session state
RFC: none (backfill, ENG-STD-002 §4.1; V-ENG-002-01) · Status: DRAFT · Quality characteristics constrained (ENG-STD-007): functional suitability, reliability

## Contract (ENG-STD-003 §6)
Accepts    : `phasectl status [--json] [--quiet, -q]`. The project is the explicit default project from config or the project inferred from the current directory; this command has no `--project` option.
Guarantees : With an active session, stdout reports the project, derived phase, eight-character session id, sum of stored turn token estimates and turn count; `--json` emits those values as `session_id`, `project`, `phase`, `tokens` and `turns`. With no active session but a closed session, stdout reports `No active session.` and `Last session: <YYYY-MM-DD> (<session-id-8>)`; JSON has `session_id`, `project`, null `phase`, stored `total_tokens` (default 0), `turns: 0` and `last_session` (the first 10 characters of `closed_at`). With no session history, stdout is `No active session.`; JSON has null `session_id`, null `phase`, `tokens: 0`, `turns: 0`, and null `last_session`. Successful paths exit 0 and make no session or graph writes. Exception: config loading may write a default config, and SQLite store initialization may create the database directory/database, schema, or migrate the `origin` column.
Refuses    : No project can be resolved → stderr `no project specified. Pass --project <name> or run from inside a project directory.`, exit 1, with no session or graph writes. Exception: config loading/store initialization precede this refusal and may write a default config or create/initialize SQLite files. Config, filesystem, SQLite, or malformed stored-data errors are not caught by this command; their exception message and exit behaviour are not specified here.

## Invariants
INV-004-01 — `status` MUST select the active session for the resolved project before consulting closed-session history. Verified by: tests/field/test_field_runner.py::test_field_runner
INV-004-02 — For an active session, the reported phase MUST be `closing_phase` when truthy, else the last stored turn's phase when turns exist, else `opening_phase`. Verified by: tests/field/test_field_runner.py::test_field_runner
INV-004-03 — Active-session token count MUST equal the sum of its stored turns' `token_estimate` values, and turn count MUST equal the number of those turns. Verified by: tests/test_spec004_status.py::test_inv_004_03_active_session_reports_stored_token_and_turn_counts
INV-004-04 — Active-session JSON MUST contain exactly `session_id`, `project`, `phase`, `tokens`, and `turns`; `session_id` MUST be the first eight characters of the stored id. Verified by: tests/field/test_field_runner.py::test_field_runner
INV-004-05 — With no active session and a closed session, status MUST report that session's id and close date; JSON MUST set `phase` to null and `turns` to zero, use `total_tokens` or zero, and set `last_session` to the first ten characters of `closed_at` (defaulting the close date to `unknown`). Verified by: tests/field/test_field_runner.py::test_field_runner
INV-004-06 — With no active or closed session, human output MUST be `No active session.` and JSON MUST report null session id, phase, and last session, with zero tokens and turns. Verified by: tests/field/test_field_runner.py::test_field_runner
INV-004-07 — `--quiet` MUST NOT alter status output or suppress an error; it is accepted but unused by the command. Verified by: tests/test_spec004_status.py::test_inv_004_07_quiet_preserves_output_and_does_not_suppress_error
INV-004-08 — On successful output, status MUST exit 0 and MUST NOT write session data to SQLite or the graph. Verified by: tests/test_spec004_status.py::test_inv_004_08_success_exits_zero_without_session_or_graph_writes
INV-004-09 — When project resolution fails, status MUST emit the stated error on stderr and exit 1. Verified by: tests/test_spec004_status.py::test_inv_004_09_unresolved_project_refuses_with_error

## Open points
- `_load_config` writes the default config file when absent, and `SQLiteStore` creates/initializes the database and may migrate its schema. These side effects occur on a status invocation despite its reporting-only purpose.
- Only the field lifecycle runner exercises status output; there are no focused status tests in `tests/`.
