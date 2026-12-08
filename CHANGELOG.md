# Changelog

All notable changes to phasectl are recorded here. The format follows
[Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), and versions
follow [Semantic Versioning](https://semver.org/) with major version 0
(eng-principles ENG-STD-001 §3.4). Entries before 2026-11-26 are backfilled
from the merged pull requests and the v0.1.0 tag.

## [Unreleased]

## [0.2.0] - 2026-12-08

### Added
- Code of conduct, issue template and pull request template for community
  contributions.
- `start` carries prior decisions into a new session as a verbatim,
  CLI-built PRIOR_DECISIONS block labelled historical (#11).
- Deterministic field-test runner, `scripts/field-test.sh` (#10).
- RFC-001 with SPEC-001 (`close`), SPEC-002 (`start`) and SPEC-003 (`chat`),
  with tests for their invariants (#13, #14).
- SPECs for `status`, `switch` and `check`, backfilled from the code; and for
  `index`, `graph`, `query`, `loose` and `auth` (SPEC-007 to SPEC-011), with
  each command's no-write guarantee scoped to its handler (#72–#74, #77, #78,
  #82).
- The conformance statement assesses the previously open rows (#75, #79).
- The live git block names the HEAD subject and changed paths, and a history
  conflict line names stale branches against the live one (#15).
- Governance: decisions, violations and questions registers, conformance
  statement, commit hooks, AGENTS.md, SECURITY.md (#12, #16, #21, #22, #24).
- CI on every pull request: ruff lint and format, pytest on Python 3.11 and
  3.13, hook tests, shellcheck and shfmt (#17, #18).
- Pin GitHub Actions to commit SHAs and enable weekly pip and GitHub Actions
  dependency updates (DECISION-001).
- Audit installed project dependencies with pip-audit in CI (DECISION-001).
- Automatic repair of unsynced closed-session graphs and `graph --rebuild` from SQLite (Q-004).

### Changed
- `scripts/field-test.sh` needs the repository under test named with
  `--repo` or `PHASECTL_FIELD_REPO`; it has no default path (Q-002).
- Context is lossless by default for `close`, `start` and `chat`. A model
  rewrite runs only with `--summarize` or `--compress`, warns on stderr and
  sits next to the verbatim source (DECISION-006, #15).
- Resume context is grounded in deterministic git state (#7).
- The indexer is a plain binary on `PATH`, not an MCP server (#2).
- Upgrading marks every existing closed session's graph as unsynced, so the first
  phasectl command rebuilds the graph for the whole history from SQLite (Q-004).
  The rebuild is idempotent, and SQLite stays the source record.

### Removed
- `docs/internal/` (pre-RFC design drafts that were out of date) and the
  parked `docs/opencode-support.md` note.

### Fixed
- Session snapshots keep the original turns (#8) and decision references (#9).
- Tool-less phases carry a guardrail in the prompt: the model has no tools,
  and a reply that still looks like tool use is marked unverified and left
  out of the `close --summarize` input; the default close snapshot applies no
  unverified-turn filter and keeps its decision lines and last two conversation
  turns verbatim (SPEC-001 INV-001-13, DECISION-006; #6, #28, #86).
- `close` warns on stderr (`warning: session graph not updated: …`) and
  still exits 0 when the graph store cannot be opened or a graph write
  fails; the session stays closed in SQLite (V-ENG-004-01, #31).
- `graph --rebuild` and the automatic retry link RFCs and DECISIONs from the same
  deterministic snapshot `close` used, not the model-derived `--summarize` text
  (Q-004). `close` stores that snapshot in `sessions.graph_summary`.
- `graph --rebuild` names an unknown or open session in its error instead of
  exiting silently, and closes its SQLite connection on every path.

## [0.1.0] - 2026-08-02

First public release.

### Added
- Phase-gated sessions: `start`, `chat`, `switch`, `close`, `status`, with
  phase prompts bundled as package data.
- Providers behind one interface: Anthropic and any OpenAI-compatible
  endpoint (OpenAI, Ollama, OpenRouter).
- `auth` with the system keychain on macOS and Linux and an environment
  variable hierarchy.
- `index`, `query`, `graph`, `check` and `loose`, with a NetworkX session graph
  persisted as JSON.
- `chat` reads stdin as context; progress goes to stderr so stdout stays clean
  for piping.
- README, man page (docs/phasectl.1) and `--help` for every command.

[Unreleased]: https://github.com/praveenprk/phasectl/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/praveenprk/phasectl/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/praveenprk/phasectl/releases/tag/v0.1.0
