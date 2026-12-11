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
  (`src/phasectl/cli.py:76-100`).

## Commands

In the inventory below, `—` means that neither the command implementation's
help/docstring nor the shipped manual states an exit status. It does not imply
that every invocation succeeds.

| Command | Arguments and options | Documented exit status |
|---|---|---|
| `start` | `--project/-p NAME`, `--phase NAME` (default `orient`), `--quiet/-q`, `--no-fuse`, repeatable `--seed PATH`, `--summarize` (`cli.py:449-483`) | 1 if a session is active or phase is unknown (`cli.py:484-488`; `phasectl.1:49-59`) |
| `chat MESSAGE` | Required message; `--model/-m NAME`, `--quiet/-q`, `--prior-session-memory/--no-prior-session-memory`, `--compress` (`cli.py:668-695`) | 3 without active session; 2 for API errors; 1 or 2 for auth errors (`cli.py:696-708`) |
| `switch` | Required `--phase NAME`; `--quiet/-q` (`cli.py:895-905`) | 3 without active session; 1 for unknown phase (`cli.py:906-912`) |
| `close` | `--quiet/-q`, `--summarize` (`cli.py:941-954`) | 3 without active session; 2 if opted-in summary fails (`cli.py:955-965`) |
| `status` | `--json`, `--quiet/-q` (`cli.py:1036-1046`) | — |
| `index` | `--project/-p NAME`, `--path PATH`, `--register-only`, `--quiet/-q` (`cli.py:1217-1238`) | 1 for missing path, missing binary, or indexer error (`cli.py:1254-1319`; `phasectl.1:157-189`) |
| `query SYMBOL` | Required symbol; `--project/-p NAME`, `--json`, `--quiet/-q` (`cli.py:1328-1345`) | 4 if no stored index or indexer error (`cli.py:1346-1352`; `phasectl.1:190-200`) |
| `graph [SESSION]` | Optional session positional argument; `--project/-p NAME`, `--json`, `--quiet/-q`, `--rebuild` (`cli.py:1381-1399`) | 1 for rebuild of a missing/open session or failed rebuild; 1 on graph query error (`cli.py:1411-1455`) |
| `loose` | `--project/-p NAME`, `--path PATH`, `--base BRANCH` (default `main`), `--json`, `--synthesize`, `--quiet/-q` (`cli.py:1472-1503`) | 1 if no repository resolves or path is not a Git repository (`cli.py:1504-1509`) |
| `check` | `--project/-p NAME`, `--json` (`cli.py:1571-1584`) | 0 unless a check is broken; 1 if any check is broken (`cli.py:1585-1603,1724-1752`; `phasectl.1:236-251`) |
| `auth set` | No options or arguments; hidden interactive key prompt (`cli.py:1755-1767`) | 1 on empty input or cancelled prompt (`cli.py:1765-1778`) |
| `auth status` | No options or arguments (`cli.py:1787-1801`) | — |
| `auth remove` | No options or arguments (`cli.py:1803-1815`) | 0 whether or not a key was removed (`cli.py:1805-1809`) |

## Audit boundary

This baseline records the current Python CLI surface and its cited documentation.
It is not a Rust implementation plan, does not recommend or approve a Rust port,
and is not approval to change the on-disk contract or any other user-visible
behavior. Any such evaluation or change requires its own authorized scope and
contract review.
