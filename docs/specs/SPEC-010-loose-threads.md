# SPEC-010 — `loose`: list outstanding work in a Git repository
RFC: none (backfill, ENG-STD-002 §4.1; V-ENG-002-01) · Status: DRAFT · Quality characteristics constrained (ENG-STD-007): functional suitability, reliability

## Contract (ENG-STD-003 §6)
Accepts    : `phasectl loose [--project P|-p P] [--path PATH] [--base BASE] [--json] [--synthesize] [--quiet|-q]`. `--project`: "Project name; uses its stored index_path as the repo. Falls back to the default_project if omitted." `--path`: "Path to any git repository. Bypasses --project and works on repos phasectl has never indexed." `--base` defaults to `main`: "Base branch to compare against. Falls back to 'master' or origin/HEAD if the requested branch doesn't exist." `--json` defaults false: "Emit the raw collected data as JSON (repo, current_branch, base, uncommitted, unmerged, stashes, unpushed, worktrees)." `--synthesize` defaults false: "Call the compression model to add one 'Most stale: …' top line naming the coldest loose thread. Requires the API key." `--quiet`/`-q` defaults false: "Drop the 'In flight across …' header line."
Guarantees : The handler resolves the repository from `--path` first; otherwise it uses the explicit project's stored `index_path`, or the active/default project (configured default, then project inferred from cwd) and its stored `index_path`. A missing requested base falls back to `master`, then `origin/HEAD`; if none resolves, `base` is null and no unmerged branches are collected. Git is invoked as a subprocess using read-only commands, each with a five-second timeout; command errors and timeouts yield missing/empty collection results. It collects uncommitted files, branches not merged into the resolved base, stashes, local branches with unpushed commits (and branches without an upstream), and worktrees. `--json` prints one JSON document with `repo`, `current_branch`, `base`, `uncommitted`, `unmerged`, `stashes`, `unpushed`, and `worktrees`. Human output is either `nothing loose in <project> — all merged and pushed.` or an `In flight across <project>:` header followed by current-branch/uncommitted summary, unmerged branches ordered coldest first, stashes, upstream-ahead branches, and extra worktrees. `--synthesize` is the only handler feature that calls the compression API; it submits up to eight unmerged branches, stashes, and unpushed branches, but not uncommitted files or worktrees. The handler itself does not write to the repository. Separately, the app callback runs `_retry_unsynced_graphs()` for every invocation except `--version`; it loads config, opens the SQLite store and may rebuild the graph for an unsynced closed session. `_load_config()` may also create the default config file if absent.
Refuses    : If no repository resolves, stderr receives `no repo: pass --path <dir> or index a project first (phasectl index --project <name> --path <dir>)` and the command exits 1. If the resolved path is not a Git work tree, stderr receives `not a git repository: <repo>` and the command exits 1. Although `--synthesize` help says it requires an API key, the synthesis helper catches all exceptions and returns an empty string; a missing key therefore does not itself produce a command refusal or nonzero exit in this handler.

## Invariants
- INV-010-01: `loose --help` MUST expose `--project`, `--path`, `--base`, `--json`, `--synthesize`, and `--quiet`, and describe the base-branch comparison option. (`tests/test_loose_command.py::test_loose_help_exposes_options_and_base_description`)
- INV-010-02: When both `--path` and `--project` are supplied, the command MUST use the explicit path. JSON output MUST contain `repo`, `current_branch`, `base`, `uncommitted`, `unmerged`, `stashes`, `unpushed`, and `worktrees`. (`tests/test_loose_command.py::test_loose_path_takes_precedence_and_json_has_contract_keys`)
- INV-010-03: When no `--path` is supplied, the command MUST use an explicit project's stored `index_path`; `--quiet` MUST omit the in-flight header while retaining remaining human output. (`tests/test_loose_command.py::test_loose_explicit_project_resolution_and_quiet_output`)
- INV-010-04: When no repository resolves, or the resolved path is not a Git repository, the command MUST exit 1 and report the corresponding refusal on stderr. (`tests/test_loose_command.py::test_loose_refuses_when_repo_cannot_resolve`, `tests/test_loose_command.py::test_loose_refuses_non_git_path`)
- INV-010-05: When the API-key provider returns no key, `--synthesize --quiet` MUST complete successfully and emit no synthesized top line. (`tests/test_loose_command.py::test_loose_missing_api_key_is_successful_and_quiet`)
- INV-010-06: Synthesis MUST return an empty line when there are no loose threads or when the provider raises an error. (`tests/test_loose_command.py::test_synthesis_without_loose_threads_does_not_call_provider`, `tests/test_loose_command.py::test_synthesis_provider_error_returns_empty_line`)
- INV-010-07: `loose.collect` MUST use the requested base when available, otherwise fall back to `master`, then `origin/HEAD`; when no base is available, it MUST return `base: null` and collect no unmerged branches. (`tests/test_loose_command.py::test_loose_collect_uses_requested_base_when_available`, `tests/test_loose_command.py::test_loose_collect_requested_base_falls_back_to_master`, `tests/test_loose_command.py::test_loose_collect_master_falls_back_to_origin_head`, `tests/test_loose_command.py::test_loose_collect_without_any_base_has_no_unmerged_branches`)

## Open points
- The project-resolution path's behavior when an explicit project's `index_path` is absent, and when neither a configured default nor cwd inference yields a usable project path, is untested. Add tests for each resolution branch.
- Git subprocess timeout handling (five seconds), nonzero exits, missing Git, and the resulting empty/default collection values are untested. Tests need to stub or control subprocess execution.
- The details of each collected data shape and filter are untested: status/numstat path handling for uncommitted files; branch-ahead counts and last-commit fields; stash parsing; no-upstream and upstream-ahead branch records; and worktree flags/current-worktree detection.
- Human rendering is untested, including the clean-repository sentence, coldest-first ordering, branch/stash/worktree rows, and how branches without an upstream are represented.
- `--quiet` behavior is verified for non-clean human output only. The clean-repository sentence and progress output on stdout/stderr are untested.
- JSON serialization and keys are covered for the `--path`-over-`--project` case; other repo-selection paths and progress output are untested.
- Missing-key synthesis is covered as successful and quiet, but output without `--quiet`, other missing-key sources, and the intended user-facing treatment of the help text's "Requires the API key" statement remain open.
- Synthesis payload contents remain untested: exclusion of uncommitted files and worktrees, the eight-branch limit, inclusion of stashes and branches with positive ahead counts, and first-line-only result.
- The handler's Git calls are read-only and use a five-second timeout, but no test verifies command arguments or that the repository is unchanged. The separate app callback can create a default config and can write/rebuild an unsynced session graph in SQLite/graph storage; tests would be needed to characterize those effects independently of the handler.

## Quality measures (ENG-STD-007)

### Functional suitability

For each contract behavior covered by a named test in INV-010-01 through
INV-010-07, the observable output and exit behavior MUST match that invariant.
This measure applies only to those named test cases; behaviors listed in Open
points are not pass/fail criteria until tests are added and mapped to an
invariant. In particular, Git command errors and timeouts are not covered by
this criterion merely because their fallback behavior is described in the
contract.

### Reliability

For the same command arguments, configuration, unchanged repository state,
and identical outcomes from each Git command, the deterministic collection
and rendering MUST be identical across repeated invocations. Git command
errors and timeouts may produce empty or missing collection results; when
their occurrence or outcome differs between invocations, the resulting
collection and rendering are not required to be identical. With
`--synthesize`, this requirement applies to the collected data, exit
behavior, and all output other than the model-generated `Most stale: …`
line; that line is explicitly nondeterministic and is not subject to this
measure. No latency or availability target is imposed.

### Pass/fail

For functional suitability, run each named test cited by INV-010-01 through
INV-010-07 and compare its observed output and exit behavior with the
invariant's specified result. A case passes only when that result is observed;
any mismatch fails the case. Functional suitability passes only when all
these named tests pass.

For reliability, run `uv run --extra dev pytest -q tests/test_loose_command.py`
ten consecutive times under the same configuration and repository state.
For each test case, compare its deterministic collection and rendered output
between its executions across the ten runs; do not compare one test case's
output with another test case's output. Reliability passes only if every run
passes and, for each test case, its collection, exit behavior, and rendering
are identical across runs, ignoring only the synthesized line when present.
The identical-Git-command-outcomes condition in the Reliability measure
applies; runs with differing Git command errors or timeouts do not establish
or fail this result and must be repeated under matching outcomes. Open-point
behaviors without a named test are unassessed, not passing or failing. No
requirement is imposed for the other ISO/IEC 25010 characteristics.
