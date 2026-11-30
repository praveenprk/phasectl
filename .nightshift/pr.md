docs(man): resolve current-main text overlap in #39 — #39

Resolve the overlapping violation-register text using current `origin/main` wording and status for `V-ENG-002-02`, including its SPEC-002 resolution evidence. Preserve #39's independent changelog and man-page additions without rewriting history.

Addresses phasectl #39, which is marked conflicting against current `main`.

Tested: `git diff --check`; `man ./docs/phasectl.1 > /dev/null`; `python -m pytest` (91 passed); `ruff check .`; `ruff format --check .`.
