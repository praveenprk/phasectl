# Python CLI surface baseline

This inventory records the shipped command surface exposed by `src/phasectl/cli.py`. Arguments below distinguish required positionals/options from optional values; bracketed defaults are shown where declared. “Not documented” means the cited command source and corresponding manual section do not state an exit status.

| Command | Purpose | Required arguments | Optional arguments | Documented exit statuses | Source |
|---|---|---|---|---|---|
| `phasectl` (global) | Invocation-wide provider overrides and version display. | None; no-argument invocation displays help. | `--model/-m NAME`, `--backend/-b NAME`, `--api-base URL`, `--version/-v/-V`. | Version callback exits 0; otherwise not documented. | `src/phasectl/cli.py`: `main`, `_version_callback` |
| `start` | Open a session in a phase. | None. | `--project/-p NAME`, `--phase NAME` (default `orient`), repeatable `--seed PATH`, `--no-fuse`, `--summarize`, `--quiet/-q`. | 1 for an active session or unknown phase. | `src/phasectl/cli.py`: `start`; `docs/phasectl.1` §COMMANDS, `start` |
| `chat` | Send a message in the active session. | `MESSAGE`. | `--model/-m NAME`, `--quiet/-q`, `--prior-session-memory/--no-prior-session-memory`, `--compress`. | 3 no active session; 2 other API errors; 1 or 2 auth errors. | `src/phasectl/cli.py`: `chat`; `docs/phasectl.1` §COMMANDS, `chat`; §EXIT CODES |
| `switch` | Change the active session phase. | `--phase NAME`. | `--quiet/-q`. | 3 no active session; 1 unknown phase. | `src/phasectl/cli.py`: `switch`; `docs/phasectl.1` §COMMANDS, `switch`; §EXIT CODES |
| `close` | Close the active session and store its snapshot. | None. | `--summarize`, `--quiet/-q`. | 3 no active session; 2 if summarization fails. Manual documents graph-update warning as exit 0. | `src/phasectl/cli.py`: `close`; `docs/phasectl.1` §COMMANDS, `close`; §EXIT CODES |
| `status` | Show current or most recent session status. | None. | `--json`, `--quiet/-q`. | Not documented. | `src/phasectl/cli.py`: `status`; `docs/phasectl.1` §COMMANDS, `status` |
| `index` | Index a project or register its path. | None. | `--project/-p NAME`, `--path PATH`, `--register-only`, `--quiet/-q`. | 1 for missing path, missing indexer, or indexer error. | `src/phasectl/cli.py`: `index`; `docs/phasectl.1` §COMMANDS, `index` |
| `query` | Search indexed project symbols. | `SYMBOL`. | `--project/-p NAME`, `--json`, `--quiet/-q`. | 4 if no stored index or indexer error/unavailable. | `src/phasectl/cli.py`: `query`; `docs/phasectl.1` §COMMANDS, `query`; §EXIT CODES |
| `graph` | Show linked closed sessions, or rebuild graph data. | None; optional positional `SESSION` (used with `--rebuild`). | `--project/-p NAME`, `--json`, `--quiet/-q`, `--rebuild`. | 1 for an unknown/not-closed rebuild session or graph query failure. | `src/phasectl/cli.py`: `graph`; `docs/phasectl.1` §COMMANDS, `graph`; §EXIT CODES |
| `loose` | List loose work in a git repository. | None. | `--project/-p NAME`, `--path PATH`, `--base BRANCH` (default `main`), `--json`, `--synthesize`, `--quiet/-q`. | 1 if no repo resolves or path is not a git repository. | `src/phasectl/cli.py`: `loose`; `docs/phasectl.1` §COMMANDS, `loose`; §EXIT CODES |
| `check` | Smoke-test configured subsystems. | None. | `--project/-p NAME`, `--json`. | 1 if any check is broken; otherwise 0. | `src/phasectl/cli.py`: `check`; `docs/phasectl.1` §COMMANDS, `check`; §EXIT CODES |
| `auth set` | Prompt for and store an API key. | None; key is read from a hidden prompt. | None. | 1 on empty input or cancelled prompt. | `src/phasectl/cli.py`: `auth_set`; `docs/phasectl.1` §COMMANDS, `auth set` |
| `auth status` | Report the API-key source. | None. | None. | Not documented. | `src/phasectl/cli.py`: `auth_status`; `docs/phasectl.1` §COMMANDS, `auth status` |
| `auth remove` | Remove stored API keys. | None. | None. | 0 whether or not a key was removed. | `src/phasectl/cli.py`: `auth_remove`; `docs/phasectl.1` §COMMANDS (manual does not document `auth remove`; status is from function docstring) |

## Audit boundary

This is an inventory, not a Rust implementation plan or approval to change the on-disk contract. Edge cases, configuration semantics, and persistence behavior are follow-up audit work and are not asserted here.
