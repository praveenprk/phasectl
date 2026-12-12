# SPEC-006 — `check`: report subsystem health
RFC: none (backfill, ENG-STD-002 §4.1; V-ENG-002-01) · Status: DRAFT · Quality characteristics constrained (ENG-STD-007): functional suitability, reliability

## Contract (ENG-STD-003 §6)
Accepts    : `phasectl check [--project P|-p P] [--json]`.
Guarantees : No LLM or API call is made. The command loads configuration, chooses the project from `--project`, `defaults.project`, the longest matching configured index path for cwd, or the enclosing git repository basename. It runs config, auth, db, phases, index, indexer, and git checks independently, recording each as `ok`, `unconfigured`, or `fail`. Human output is one line per result on stdout, with ✓, —, or ✗ respectively. JSON output is one JSON document on stdout with `ok`, `project` (string or null), and `checks` entries containing `name`, boolean `ok` (true only for status `ok`), `status`, and `message`. No intentional stderr output is produced by the handler; a failing command-entry retry may warn on stderr, and this statement applies to the check rows. Exception: the shared command callback runs `_retry_unsynced_graphs()` before the checks; it may rebuild the graph of an unsynced closed session. Exit 0 if no result has status `fail`; exit 1 if any does. The db check queries the session count and writes no session or turn rows; opening the store may create the database file/schema or migrate its schema. The check handler writes no graph data.
Refuses    : Any subsystem check that raises an exception is recorded as `fail` with message `error: <exception text>` and remaining checks run. A phase that fails to load is omitted from the loaded-phase list; if none load, `phases` is `fail` with message `no phases loadable`. An absent API key, missing project/index path, absent indexer executable, or non-git repository is reported as `unconfigured` and does not by itself cause nonzero exit. A configured but missing index directory is `fail` with message `'<project>' path missing: <path>`. If `_load_config()` itself fails before checks begin, the exception propagates; no check rows or command-defined exit code are produced. The config loader creates a default config file when missing, and store initialization can create files/schema before results are prepared. A failed command-entry graph retry warns on stderr and does not change check rows or exit code.

## Quality measures (ENG-STD-007)

- Functional suitability: measured by whether the observable check rows, output formats, project selection, and exit status satisfy the contract and INV-006-01..08; verified by the cited tests for INV-006-01..05 and -07..08, including `test_inv_006_01_command_entry_retry_may_write_graph`. INV-006-06 verification is partial, as noted below.
- Reliability: measured by whether subsystem exceptions are reported as failed rows, later checks still run, and exit status follows the presence of failed rows; verified by INV-006-02 and -03 and their cited tests.
- Performance efficiency: No requirement.
- Compatibility: No requirement.
- Usability: No requirement.
- Interaction capability: No requirement.
- Security: No requirement.
- Maintainability: No requirement.
- Flexibility: No requirement.
- Portability: No requirement.

## Invariants
INV-006-01 — `check` MUST make no LLM/API request and the `check` handler MUST NOT write to the graph; the documented command-entry graph retry is the exception. Verified by: `test_check_does_not_make_api_request_or_write_graph`; `test_inv_006_01_command_entry_retry_may_write_graph`
INV-006-02 — Every subsystem-level exception MUST become a failed result row without preventing later subsystem checks from running. Verified by: `test_check_catches_subsystem_exceptions_and_continues`
INV-006-03 — Each status `fail` MUST make the overall result false and produce exit 1; with no `fail`, the command MUST exit 0, including when one or more results are `unconfigured`. Verified by: `test_check_exit_status_follows_result_statuses`
INV-006-04 — JSON mode MUST emit one JSON document with `ok`, nullable `project`, and checks whose entries include `name`, `ok`, `status`, and `message`; `ok` MUST be true only for status `ok`. Verified by: `test_check_json_shape_and_ok_semantics`
INV-006-05 — Human mode MUST print one line per result to stdout, using ✓ for `ok`, — for `unconfigured`, and ✗ for `fail`. Verified by: `test_check_human_output_uses_status_markers`; `test_check_human_output_uses_each_rows_status_marker`
INV-006-06 — The `db` check MUST query the SQLite `sessions` count and MUST NOT write session or turn rows or graph data; opening the store may create the database file/schema or migrate the schema. Verified by: `test_check_db_counts_sessions_without_writing_data`; `test_check_db_initialization_does_not_write_rows` (database rows remain empty and no graph file is created); `test_check_db_migration_does_not_write_session_or_turn_rows` (all seeded session/turn values and existing graph data remain unchanged).
INV-006-07 — Project selection MUST prefer the explicit `--project`, then configured default, then cwd inference; cwd inference MUST prefer the longest matching configured index path, otherwise the enclosing Git repository basename. Verified by: `test_check_project_precedence_and_longest_matching_index`; `test_check_project_falls_back_to_git_repository_basename`
INV-006-08 — Absent auth key, missing project/index path, absent indexer, and non-Git repository MUST be reported as unconfigured rather than failed. Verified by: `test_check_unconfigured_conditions_do_not_fail`

## Open points
- `check` creates the default config file when missing before result rows are prepared, despite being a health check.
- The shared command callback runs a command-entry graph retry (`_retry_unsynced_graphs()`) before the checks; it may rebuild the graph of an unsynced closed session and, on failure, prints a warning on stderr.
- `SQLiteStore(db_path)` may create the sessions database as part of opening it; this SPEC does not claim the check is filesystem-read-only.
