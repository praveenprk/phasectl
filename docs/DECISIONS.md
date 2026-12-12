# DECISIONS.md
# phasectl — Decisions Register
# Append only. A decision may be superseded. It is never removed.
# Format: ID — Title | Date | Refs | Decision | Reason | Risk | Status
#
# DECISION-002..005 are backfilled on 2026-11-08 from decisions already made
# in git history. Their reasons are only what the cited commits and docs
# record. Nothing is reconstructed beyond that.

---

## DECISION-001 — Adopt eng-principles

Date    : 2026-11-08
Refs    : eng-principles ENG-DEC-001, ENG-STD-001..007 (at eng-principles 122672d)
Decision: phasectl adopts eng-principles. Registers live in docs/:
          DECISIONS.md, VIOLATIONS.md, conformance/phasectl-ICS.md. Hooks are
          vendored from eng-principles hooks/ into scripts/hooks/, with
          phasectl's own `anchors` policy. Agent instructions live in AGENTS.md.
          Gaps found on adoption are registered as V-ENG-NNN-NN (violations of
          an ENG standard, numbered by standard).
Reason  : One discipline across all projects (eng-principles ENG-DEC-001).
          Adoption makes phasectl's actual state visible instead of implied.
Risk    : Commits before adoption stay unanchored. History is not rewritten.
Status  : ACCEPTED

---

## DECISION-002 — The user's codebase is read-only

Date    : 2026-08-02 (backfilled 2026-11-08)
Refs    : commit ea27831; README.md §Security ("Never writes to your codebase"); docs/phasectl.1
Decision: phasectl reads git state and indexed symbols. It never writes,
          modifies, or deletes files in the user's codebase.
Reason  : As recorded in ea27831: "codify read-only codebase invariant".
Risk    : none recorded
Status  : ACCEPTED

---

## DECISION-003 — The indexer is a plain binary on PATH, not an MCP server

Date    : 2026-08-13 (backfilled 2026-11-08)
Refs    : commit ccb6244 (PR #2)
Decision: phasectl shells out to `<indexer> index <path>` and
          `<indexer> query <term>`. The MCP JSON-RPC handshake and dynamic tool
          discovery are removed. The config key `tools.mcp_command` becomes
          `tools.indexer_command`. The tool loop exposes one fixed tool,
          `search_symbols`.
Reason  : As recorded in ccb6244: it mirrors the pattern `phasectl index`
          already used, and "no AI is involved in indexing/query dispatch".
          (It is consistent with eng-principles ENG-P-13: plain binary, plain contract.)
Risk    : none recorded
Status  : ACCEPTED

---

## DECISION-004 — Providers are swappable behind one interface

Date    : backfilled 2026-11-08 (original date not recorded)
Refs    : src/phasectl/provider.py `LLMProvider`; CONTRIBUTING.md §Add a provider
Decision: Every LLM backend implements the `LLMProvider` ABC (chat, compress)
          and is selected via `get_provider()`. User-facing strings stay
          provider-agnostic.
Reason  : As recorded in README/CONTRIBUTING: provider-agnostic operation
          (Anthropic, OpenAI, Ollama, OpenRouter, OpenAI-compatible).
Risk    : none recorded
Status  : ACCEPTED

---

## DECISION-005 — Resume context is grounded in deterministic git state

Date    : 2026-10-26 (backfilled 2026-11-08)
Refs    : commit 11efffb (PR #7); tests/test_context_boundary_v0.py, tests/test_integrated_boundary_v0.py, tests/test_resume_grounding.py
Decision: Git state in the resume block is computed outside LLM synthesis.
          Fabricated git-state defaults are eliminated, and provenance is
          preserved when assembling provider messages.
Reason  : As recorded in 11efffb ("Ground resume block Git state outside LLM
          synthesis", "Eliminate fabricated Git-state defaults").
Risk    : none recorded
Status  : ACCEPTED

---

## DECISION-006 — Context is lossless by default; model packaging is opt-in

Date    : 2026-11-08
Refs    : RFC-001; SPEC-001, SPEC-002, SPEC-003; V-ENG-002-02; DECISION-005
Decision: On every default path, context that phasectl hands to a model or to
          the next session is either computed by the CLI or copied verbatim
          from the stored turns or files, with a provenance label. No model
          rewrites context unless the user passes an explicit flag
          (`close --summarize`, `start --summarize`, `chat --compress`).
          An opted-in rewrite warns on stderr ("may cause signal loss due to
          compression"), is labelled model-derived, and is added next to the
          verbatim source. It never replaces that source. A size cap is
          stated in the text the model sees, never applied silently.
Reason  : phasectl's value is continuity and authority. Experiment 002 showed
          a default model rewrite (the resume synthesis) losing every decision
          ID (0/12). Per-fact recovery (PRs #9, #11) leaves all other facts
          exposed. Rejected: keeping model steps on by default with better
          prompts (still loses silently), and removing model packaging
          entirely (summaries stay useful on demand).
Risk    : Verbatim context is larger than a summary. Sessions can exceed a
          phase budget sooner, and the user then chooses `--compress` or a
          new session. Raw history may be read by a model as current state;
          it is labelled historical, and CURRENT_GIT_STATE stays the
          authority (DECISION-005).
Status  : ACCEPTED (governor, 2026-11-26)

---

## DECISION-007 — A contributor's own questions are answered by their Recommend option

Date    : 2026-11-25
Refs    : docs/QUESTIONS.md; Q-001; eng-principles ENG-DEC-010, ENG-DEC-012,
          ENG-STD-005 §2.5; fid DECISION-010; factory-protocol DECISION-006
Decision: On 2026-11-25 the governor directed that, for each question a
          contributor raises in docs/QUESTIONS.md, its Recommend option is
          taken as the governor's answer and recorded, in the same pull
          request, as
          `ANSWERED (governor, standing rule 2026-11-25): <option>`,
          followed by any DECISION entry that answer needs.
          The rule covers only questions the contributor raises in that
          pull request, not OPEN entries raised by others. It does not
          cover merging `security`-labelled pull requests, changing
          repository or host settings (rulesets, branches, labels), or
          creating or signing tags: those stay with the governor.
          A pull request that records an answer under this rule is merged
          by the governor, as a security-related change is. This mirrors
          fid DECISION-010 and factory-protocol DECISION-006.
Reason  : Routine judgments should not block merges into `main` while the
          governor is away (`commit-check / questions`). The rule was given
          only in a working session, and Q-001 is the first answer recorded
          under it. This entry puts its authority where a reader of
          docs/QUESTIONS.md can find it.
Risk    : A contributor answers its own question, so a weak Recommend
          becomes the answer. Once `stable` exists, an agent could otherwise
          raise a question, answer it and merge the pull request
          unreviewed. Bounded by: such a pull request is merged only by the
          governor; the answer is visible in the pull request and the
          register; the governor can overrule it by a later entry; the
          exclusions keep security merges, settings and tags with the
          governor; and the governor may withdraw the rule by superseding
          this entry.
Status  : ACCEPTED (governor, 2026-11-26; backfilled, in effect since 2026-11-25)

---

## DECISION-008 — An agent merges a pull request that only records a first-hand governor acceptance

Date    : 2026-11-26
Refs    : DECISION-007; AGENTS.md Roles; eng-principles ENG-DEC-012,
          ENG-STD-005 §2.6; #25
Decision: A pull request whose only change records something the governor
          has already accepted first-hand, such as a decision's acceptance
          or a question's answer, may be merged by an automated contributor
          once every required check passes and the reviewing session's
          review is ok. A pull request labelled `security` still waits for
          the governor. The acceptance must have been given by the governor
          directly, not relayed between sessions, and the pull request names
          where it was given.
          This narrows DECISION-007's safeguard for one case. An answer
          that a contributor records under the standing rule is not a
          first-hand acceptance, so that pull request is still merged by
          the governor.
Reason  : Recording an acceptance the governor has already given adds no
          new judgment. Waiting for the governor to merge it only delays
          the register (#25). The governor asked on 2026-11-26 for the rule
          to be recorded in each repository; engineering-fa relayed the
          request.
Risk    : An agent could claim an acceptance the governor never gave.
          Bounded by: the pull request names where the acceptance was
          given; the reviewing session checks it; the change is limited to
          recording it; and the governor can revert or supersede it.
Status  : ACCEPTED (governor, 2026-11-26, by merging #27)

---

## DECISION-009 — Document field-test runner exit statuses

Date    : 2026-12-11
Refs    : DECISION-009; eng-principles ENG-DEC-011; scripts/field-test.sh
Decision: The phasectl manual documents the field-test runner's usage,
          validation, missing-Python, and propagated command/pytest exit
          statuses separately from phasectl CLI exit codes.
Reason  : Users need to distinguish runner failures from phasectl command
          failures when diagnosing a field-test run.
Risk    : Documentation can drift from the runner; keep its statuses aligned
          with scripts/field-test.sh.
Status  : ACCEPTED

---

## ENG-DEC-011 — Record field-test environment evidence

Refs    : docs/conformance/phasectl-ICS.md; eng-principles ENG-DEC-011
Decision: Assess the field-test runner's environment and exit-status evidence
          in the ICS. The Bash shebang selects an interpreter, not a minimum
          shell environment. The runner's exit statuses are documented
          separately from phasectl CLI exit codes in the manual.
Reason  : Keep conformance evidence scoped to what the cited documentation
           and runner establish.
 Risk    : Environment support remains unassessed until its minimums are
           established for each tool.
Status  : RECORDED
