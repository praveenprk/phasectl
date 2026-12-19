#!/bin/sh
set -eu

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
expected=$(mktemp)
rows=$(mktemp)
committed=$(mktemp)
trap 'rm -f "$expected" "$rows" "$committed"' EXIT HUP INT TERM
cp "$root/docs/VIOLATIONS.md" "$expected"
"$root/scripts/gen-violations.sh"
cmp -s "$expected" "$root/docs/VIOLATIONS.md"
grep -Fqx '# Append only. No violation is ever removed. A violation may be marked' "$root/docs/VIOLATIONS.md"
grep -Fqx '# RESOLVED with date and commit reference.' "$root/docs/VIOLATIONS.md"

for entry in "$root"/docs/violations/*.md; do
    id=${entry##*/}
    id=${id%.md}
    spec=$(sed -n 's/^SPEC says : //p' "$entry" | head -n 1)
    standard=$(printf '%s\n' "$spec" | sed -n 's/^\(ENG-STD-[0-9][0-9][0-9]\).*/\1/p')
    clauses=$(printf '%s\n' "$spec" | grep -oE '§[0-9]+(\.[0-9]+)*' | awk '!seen[$0]++ { if (n++) printf ", "; printf "%s", $0 } END { print "" }')
    if [ -n "$clauses" ]; then
        standard="$standard $clauses"
    else
        standard=$(printf '%s\n' "$spec" | sed 's/ —.*//')
    fi
    severity=$(sed -n 's/^Severity  : //p' "$entry" | head -n 1)
    status=$(sed -n 's/^Status    : //p' "$entry" | head -n 1 | sed 's/ —.*//; s/ (.*//')
    printf '| %s | %s | %s | %s |\n' "$id" "$standard" "$severity" "$status" >> "$rows"
done
grep '^| V-' "$root/docs/VIOLATIONS.md" > "$committed"
cmp "$rows" "$committed"
