# QUESTIONS.md — phasectl

Open questions for the governor, one entry per question, in the format of
eng-principles templates/question.md (ENG-DEC-010, refined by ENG-DEC-012;
ENG-STD-005 §2.4). An entry is added by the pull request that raises it,
and the governor answers on that pull request. The `commit-check /
questions` job (eng-principles hooks/check-questions, run through
.github/workflows/commit-check.yml) fails while any entry is OPEN. An
answer that changes phasectl's behaviour or policy becomes a DECISION entry
in docs/DECISIONS.md. Entries are never deleted (ENG-STD-006 §2.1).
A question a contributor raises is answered by its Recommend option under the
governor's standing rule (DECISION-007); a pull request that records such an
answer is merged by the governor, as a security-related change is.

Format:

    ### Q-<NNN>
    Scenario : <what a real user does, in what situation; no code>
    Options  : A — <choice>: <what it changes>
               B — <choice>: <what it changes>
    Recommend: <A or B>, because <reason>
    Raised by: <the pull request into main that raises it>
    Status   : OPEN | ANSWERED (governor, YYYY-MM-DD): <answer> → <DECISION-NNN, or "no change">

---

### Q-001
Scenario : The governor releases phasectl after the move to `main` and
           `stable`. `main` keeps linear history: pull requests merge by
           rebase and the ruleset requires it. The governor now opens a
           `main` → `stable` pull request to promote the release, and has to
           choose how it lands on `stable`.
Options  : A — Merge commit: `stable` gets one merge commit per promotion,
               whose second parent is the `main` commit released. `main`
               stays linear because nothing merges back into it. The `stable`
               ruleset allows Merge only and does not require linear history.
               Same as eng-principles and factory-protocol (ENG-DEC-012).
           B — Linear `stable`: `stable` is fast-forwarded to the released
               `main` commit, so both branches stay linear and share commits.
               GitHub pull requests cannot fast-forward, so the governor
               pushes `stable` directly. Its ruleset needs the governor as
               a bypass actor, and the promotion has no pull request.
Recommend: A, because the promotion stays a reviewed pull request with
           required checks, each merge commit marks exactly one release on
           `stable`, it matches the other repositories, and the linear-history
           rule still holds where it matters: on `main`, where work lands.
Raised by: this pull request (docs/ENG-DEC-012-main-stable-roles)
Status   : ANSWERED (governor, standing rule 2026-11-25): A → no change (applies ENG-DEC-012; DECISION-007)

### Q-002
Scenario : A contributor runs the field test (`scripts/field-test.sh`, or
           the runner in tests/field) to check phasectl against a real
           repository. Until now the runner fell back to a fixed path, a
           private project on the maintainer's machine, when no repository
           was named.
Options  : A — No default: the contributor names the repository with
               `--repo PATH` or `PHASECTL_FIELD_REPO`. Without one, the
               script prints how to name it and exits 2, and the runner
               raises an error. The private project's name leaves the repo.
           B — Keep the default path: it works with no arguments on the
               maintainer's machine and fails with "external repository does
               not exist" everywhere else.
Recommend: A, because the default only works on one machine, names a private
           project in a public repository, and makes every other contributor
           discover the flag by failing.
Raised by: this pull request (chore/DECISION-001-cleanup)
Status   : ANSWERED (governor, standing rule 2026-11-25): A → no change (DECISION-007)

### Q-003
Scenario : A user runs `phasectl close`. The session is stored, but the graph
           store cannot be opened or a graph write fails.
Options  : A — Print `warning: session graph not updated: <exception class>: <message>`
           on stderr, exit 0, and keep the one stdout line. The session is
           closed and SQLite holds it.
           B — Print the same message as `error: …` and exit 1. The session is
           already closed, so re-running `close` cannot retry.
Recommend: A, because the session's record is already safe in SQLite, a
           non-zero exit would report a close that succeeded as failed, and
           re-running cannot recover.
Raised by: this pull request (ns/phasectl-v00401-graph-warning)
Status   : ANSWERED (governor, standing rule 2026-11-25): A → no change (DECISION-007)

### Q-004
Scenario : `close` commits the session to SQLite, then writes the graph
           (`src/phasectl/cli.py:981-989`). If that write fails, it warns
           (Q-003 A) and the graph stays partial: `close` on a closed
           session exits 3 because no session is active. SQLite turns are
           the source record. The
           graph uses MERGE-like upserts, not CREATE:
           `src/phasectl/graph.py:127-135,169-179`; stable node keys and
           duplicate-edge checks make rebuilding idempotent. Like a bank
           rebuilding a customer-facing balance view from its ledger when
           the view falls behind, the view is never the record.
Options  : A — Set a `graph_synced` flag on the session row only after a
                successful graph write. Every phasectl command first retries
                graph writes for closed sessions with the flag unset, rebuilt
                from SQLite, and warns on failure. `phasectl graph --rebuild
                [SESSION]` (to be added with this answer) does the same on
                demand.
            B — Only the explicit `phasectl graph --rebuild [SESSION]` (to
                be added with this answer); nothing automatic. `close`'s
                warning names it.
            C — Leave it: the warning is the whole remedy; document that the
                graph can lag.
Recommend: A, because the failure repairs itself without anyone noticing a
            warning, SQLite stays the single record, and rebuilding uses the
            same code path either way; `graph --rebuild` (to be added with
            this answer) provides the on-demand path.
Raised by: V-ENG-004-01 (Fix line); master review of phasectl #57
Status   : ANSWERED (governor, 2026-12-04, review on PR #57): A, as
               recommended; the change must come with tests that cover the
               failed write, the automatic retry and `graph --rebuild`.

### Q-005
Scenario : A contributor runs `uv run --extra dev pytest` in a fresh clone
           of phasectl. uv writes an uv.lock file. The file is not tracked
           on main and not in .gitignore, so it shows as an untracked
           change; the nightly runner then refuses to open the pull request
           because the worktree is dirty, and correct work is lost at the
           push step.
Options  : A — Track uv.lock in git, as applications do: the lock file pins
               the exact resolved dependency versions, and the dev extra
               already pins ruff, shellcheck and shfmt exactly.
           B — Add uv.lock to .gitignore and do not track it: the lock file
               is a local artefact, and the resolution stays free to change.
           C — Change nothing in the repository: the nightly runner cleans
               the worktree instead, and phasectl keeps no lock file and no
               ignore rule.
Recommend: A, because phasectl already pins its dev tooling exactly (ruff
           0.17.6, shellcheck-py, shfmt-py) and the lock extends those exact
           pins to the whole dependency resolution, so every contributor and
           the nightly runner works from the same environment and the
           worktree stays clean without a runner-side workaround.
Raised by: this pull request (docs/questions-uv-lock)
Status   : ANSWERED (governor, 2026-12-10): A → DECISION-009
Answer   : A, refined: track uv.lock, and make CI install from it with
           `uv sync --locked` so the lock is the environment that is tested
           (a lock CI never reads drifts silently). Dependabot's uv
           ecosystem keeps it current. Precedent: Cargo's 2023 guidance to
           commit Cargo.lock for all packages; npm (package-lock.json),
           Go (go.sum) and uv's own docs say commit the lock file.
