#!/bin/sh
set -eu

root=$(CDPATH='' cd "$(dirname "$0")/.." && pwd)
out=$root/docs/VIOLATIONS.md
tmp=$out.tmp
trap 'rm -f "$tmp" "$tmp.trim"' 0 HUP INT TERM

{
    cat << 'EOF'
# VIOLATIONS.md
# phasectl — Violations Register
# Generated from docs/violations/*.md; do not edit.
#
# Append only. No violation is ever removed. A violation may be marked
# RESOLVED with date and commit reference.
#
# Severity (eng-principles ENG-STD-006 §2.3):
#   CRITICAL — a MUST is broken now · HIGH — a MUST is degraded
#   MEDIUM — a SHOULD is broken · LOW — debt
# Severities of V-ENG-002-01..006-01 confirmed by the governor (PK), 2026-11-08.
#
# IDs: V-ENG-<standard>-<NN> = violation of an eng-principles standard.
#      V-<SPEC>-<NN>         = violation of a phasectl SPEC (none exist yet).

## Summary (generated)

| ID | Standard | Severity | Status |
|----|----------|----------|--------|
EOF
    for entry in "$root"/docs/violations/*.md; do
        id=${entry##*/}
        id=${id%.md}
        standard=$(sed -n 's/^SPEC says : \([^—]*\) —.*/\1/p' "$entry" | head -n 1)
        severity=$(sed -n 's/^Severity  : //p' "$entry" | head -n 1)
        status=$(sed -n 's/^Status    : //p' "$entry" | head -n 1 | sed 's/ —.*//; s/ (.*//')
        printf '| %s | %s | %s | %s |\n' "$id" "$standard" "$severity" "$status"
    done
    set -- "$root"/docs/violations/*.md
    total=$#
    counts=$(awk '
        /^Status    : OPEN/ { open++ }
        /^Status    : RESOLVED/ { resolved++ }
        END { printf "%d %d", open, resolved }
    ' "$root"/docs/violations/*.md)
    open=$(printf '%s\n' "$counts" | cut -d ' ' -f 1)
    resolved=$(printf '%s\n' "$counts" | cut -d ' ' -f 2)
    printf '\nCount: %s total, %s open, %s resolved.\n' "$total" "$open" "$resolved"
    printf '\n---\n\n'
    for entry in "$root"/docs/violations/*.md; do
        id=${entry##*/}
        id=${id%.md}
        printf '### %s\n' "$id"
        sed '1,2d' "$entry" | sed -e '${/^$/d;}'
    done
} > "$tmp"
awk '
    { lines[NR] = $0 }
    END {
        while (NR > 0 && lines[NR] == "") NR--
        for (i = 1; i <= NR; i++) print lines[i]
    }
' "$tmp" > "$tmp.trim"
mv "$tmp.trim" "$tmp"
mv "$tmp" "$out"
trap - 0 HUP INT TERM
