# Python CLI surface baseline

Issue: #4
Anchor: V-ENG-002-01

This is an inventory of the shipped Python CLI, not a proposal. Commands and
options are implemented in `src/phasectl/cli.py`; the installed entry point is
`phasectl` (`pyproject.toml:46-47`). The manual documents the public synopsis
and command forms in `docs/phasectl.1:4-10,48-53,79-83,103-106,112-115,
140-143,157-163,190-217,236-239,252-264`.

## Global surface

- `phasectl [--model/-m NAME] [--backend/-b NAME] [--api-base URL] COMMAND
  [OPTIONS] [ARGS]`; the implementation provides `--version/-v/-V`
  (`src/phasectl/cli.py:146-182`), while help is provided by Typer. The cited
  implementation defines no shell completion option
  (`src/phasectl/cli.py:114-182`; `docs/phasectl.1:4-10`).
- Defaults for the optional `project` parameter come from configuration.
  Global options override configured model/backend/API base
  (`src/phasectl/cli.py:307-316,339-375`).

## Commands

In the inventory below, `—` means that neither the command implementation's
help/docstring nor the shipped manual states an exit status. It does not imply
that every invocation succeeds.

| Command | Purpose | Required arguments | Optional arguments | Documented exit statuses | Source |
|---|---|---|---|---|---|
| `phasectl` (global) | Invocation-wide provider overrides and version display. | None; no-argument invocation displays help. | `--model/-m NAME`, `--backend/-b NAME`, `--api-base URL`, `--version/-v/-V`. | Version callback exits 0; otherwise not documented. | `src/phasectl/cli.py`: `main`, `_version_callback` |
| `start` | Open a session in a phase. | None. | `--project/-p NAME`, `--phase NAME` (default `orient`), repeatable `--seed PATH`, `--no-fuse`, `--summarize`, `--quiet/-q` (`cli.py:449-483`). | 1 for an active session or unknown phase (`cli.py:484-488`; `phasectl.1:49-59`). | `src/phasectl/cli.py`; `docs/phasectl.1` |
| `chat` | Send a message in the active session. | `MESSAGE`. | `--model/-m NAME`, `--quiet/-q`, `--prior-session-memory/--no-prior-session-memory`, `--compress` (`cli.py:668-695`). | 3 no active session; 2 other API errors; 1 or 2 auth errors (`cli.py:696-708`). | `src/phasectl/cli.py`; `docs/phasectl.1` |
| `switch` | Change the active session phase. | `--phase NAME`. | `--quiet/-q` (`cli.py:895-905`). | 3 no active session; 1 unknown phase (`cli.py:906-912`). | `src/phasectl/cli.py`; `docs/phasectl.1` |
| `close` | Close the active session and store its snapshot. | None. | `--summarize`, `--quiet/-q` (`cli.py:941-954`). | 3 no active session; 2 if summarization fails (`cli.py:955-965`). Manual documents graph-update warning as exit 0. | `src/phasectl/cli.py`; `docs/phasectl.1` |
| `status` | Show current or most recent session status. | None. | `--json`, `--quiet/-q` (`cli.py:1036-1046`). | — | `src/phasectl/cli.py`; `docs/phasectl.1` |
| `index` | Index a project or register its path. | None. | `--project/-p NAME`, `--path PATH`, `--register-only`, `--quiet/-q` (`cli.py:1217-1238`). | 1 for missing path, missing indexer, or indexer error (`cli.py:1254-1319`; `phasectl.1:157-189`). | `src/phasectl/cli.py`; `docs/phasectl.1` |
| `query` | Search indexed project symbols. | `SYMBOL`. | `--project/-p NAME`, `--json`, `--quiet/-q` (`cli.py:1328-1345`). | 4 if no stored index or indexer error/unavailable (`cli.py:1346-1352`; `phasectl.1:190-200`). | `src/phasectl/cli.py`; `docs/phasectl.1` |
| `graph` | Show linked closed sessions, or rebuild graph data. | None; optional positional `SESSION` (used with `--rebuild`). | `--project/-p NAME`, `--json`, `--quiet/-q`, `--rebuild` (`cli.py:1381-1399`). | 1 for an unknown/not-closed rebuild session or graph query failure (`cli.py:1411-1455`). | `src/phasectl/cli.py`; `docs/phasectl.1` |
| `loose` | List loose work in a git repository. | None. | `--project/-p NAME`, `--path PATH`, `--base BRANCH` (default `main`), `--json`, `--synthesize`, `--quiet/-q` (`cli.py:1472-1503`). | 1 if no repo resolves or path is not a git repository (`cli.py:1504-1509`). | `src/phasectl/cli.py`; `docs/phasectl.1` |
| `check` | Smoke-test configured subsystems. | None. | `--project/-p NAME`, `--json` (`cli.py:1571-1584`). | 0 unless a check is broken; 1 if any check is broken (`cli.py:1585-1603,1724-1752`; `phasectl.1:236-251`). | `src/phasectl/cli.py`; `docs/phasectl.1` |
| `auth set` | Prompt for and store an API key. | None; key is read from a hidden prompt (`cli.py:1755-1767`). | None. | 1 on empty input or cancelled prompt (`cli.py:1765-1778`). | `src/phasectl/cli.py`; `docs/phasectl.1` |
| `auth status` | Report the API-key source. | None (`cli.py:1787-1801`). | None. | — | `src/phasectl/cli.py`; `docs/phasectl.1` |
| `auth remove` | Remove stored API keys. | None (`cli.py:1803-1815`). | None. | 0 whether or not a key was removed (`cli.py:1805-1809`). | `src/phasectl/cli.py` (manual does not document `auth remove`; status is from function docstring) |

## Audit boundary

This baseline records the current Python CLI surface and its cited documentation.
It is not a Rust implementation plan, does not recommend or approve a Rust port,
and is not approval to change the on-disk contract or any other user-visible
behavior. Any such evaluation or change requires its own authorized scope and
contract review.
