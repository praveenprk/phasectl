#!/bin/sh
set -eu

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
expected=$(mktemp)
trap 'rm -f "$expected"' EXIT HUP INT TERM
cp "$root/docs/VIOLATIONS.md" "$expected"
"$root/scripts/gen-violations.sh"
cmp -s "$expected" "$root/docs/VIOLATIONS.md"
grep -Fqx '# Append only. No violation is ever removed. A violation may be marked' "$root/docs/VIOLATIONS.md"
grep -Fqx '# RESOLVED with date and commit reference.' "$root/docs/VIOLATIONS.md"
grep -Fqx '| V-ENG-002-02 | ENG-STD-002 §1.1 | CRITICAL (per §4.1; proposed, governor to confirm) | RESOLVED |' "$root/docs/VIOLATIONS.md"
grep -Fqx '| V-ENG-005-01 | ENG-STD-005 §1.3 | HIGH | RESOLVED |' "$root/docs/VIOLATIONS.md"
