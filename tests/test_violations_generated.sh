#!/bin/sh
set -eu

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
expected=$(mktemp)
trap 'rm -f "$expected"' EXIT HUP INT TERM
cp "$root/docs/VIOLATIONS.md" "$expected"
"$root/scripts/gen-violations.sh"
cmp -s "$expected" "$root/docs/VIOLATIONS.md"
