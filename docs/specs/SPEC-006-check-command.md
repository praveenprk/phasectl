# SPEC-006 — `check`: report subsystem health
RFC: none (backfill, ENG-STD-002 §4.1; V-ENG-002-01) · Status: DRAFT · Quality characteristics constrained (ENG-STD-007): functional suitability, reliability

## Contract (ENG-STD-003 §6)
Accepts    : `phasectl check [--project P|-p P] [--json]`.
Guarantees : No LLM or API call is made. The command loads configuration, chooses the project from `--project`, `defaults.project`, the longest matching configured index path for cwd, or the enclosing git repository basename. It runs config, auth, db, phases, index, indexer, and git checks independently, recording each as `ok`, `unconfigured`, or `fail`. Human output is one line per result on stdout, with ✓, —, or ✗ respectively. JSON output is one JSON document on stdout with `ok`, `project` (string or null), and `checks` entries containing `name`, boolean `ok` (true only for status `ok`), `status`, and `message`. No intentional stderr output is produced. Exit 0 if no result has status `fail`; exit 1 if any does. The database is opened and queried for the session count; no SQLite or graph data is written.
Refuses    : Any subsystem check that raises an exception is recorded as `fail` with message `error: <exception text>` and remaining checks run. A phase that fails to load is omitted from the loaded-phase list; if none load, `phases` is `fail` with message `no phases loadable`. A missing config file, absent API key, missing project/index path, absent indexer executable, or non-git repository is reported as `unconfigured` and does not by itself cause nonzero exit. A configured but missing index directory is `fail` with message `'<project>' path missing: <path>`. If `_load_config()` itself fails before checks begin, the exception propagates; no check rows or command-defined exit code are produced. The config loader creates a default config file when it does not exist, so that path changes the filesystem; successful database access opens/creates the SQLite database as determined by `SQLiteStore`. No graph writes occur.

## Invariants
INV-006-01 — `check` MUST make no LLM/API request and MUST NOT write to the graph. Verified by: `test_check_does_not_make_api_request_or_write_graph`
INV-006-02 — Every subsystem-level exception MUST become a failed result row without preventing later subsystem checks from running. Verified by: `test_check_catches_subsystem_exceptions_and_continues`
INV-006-03 — Each status `fail` MUST make the overall result false and produce exit 1; with no `fail`, the command MUST exit 0, including when one or more results are `unconfigured`. Verified by: `test_check_exit_status_follows_result_statuses`
INV-006-04 — JSON mode MUST emit one JSON document with `ok`, nullable `project`, and checks whose entries include `name`, `ok`, `status`, and `message`; `ok` MUST be true only for status `ok`. Verified by: `test_check_json_shape_and_ok_semantics`
INV-006-05 — Human mode MUST print one line per result to stdout, using ✓ for `ok`, — for `unconfigured`, and ✗ for `fail`. Verified by: `test_check_human_output_uses_status_markers`; `test_check_human_output_uses_each_rows_status_marker`
INV-006-06 — The `db` check MUST query the SQLite `sessions` count and MUST NOT write SQLite or graph data. Verified by: `test_check_db_counts_sessions_without_writing_data`
INV-006-07 — Project selection MUST prefer the explicit `--project`, then configured default, then cwd inference; cwd inference MUST prefer the longest matching configured index path, otherwise the enclosing Git repository basename. Verified by: `test_check_project_precedence_and_longest_matching_index`; `test_check_project_falls_back_to_git_repository_basename`
INV-006-08 — Missing config, absent auth key, missing project/index path, absent indexer, and non-Git repository MUST be reported as unconfigured rather than failed. Verified by: `test_check_unconfigured_conditions_do_not_fail`

## Open points
- `_load_config()` may create the default config file before any result rows are prepared, despite the command being a health check.
- `SQLiteStore(db_path)` may create the sessions database as part of opening it; this SPEC does not claim the check is filesystem-read-only.
