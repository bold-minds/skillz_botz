#!/usr/bin/env bash
# Print the references of the areas given, in the order given: the rules the work must follow.
# Usage: scripts/guides.sh <area> [<area> ...]
# An area is a file `references/<area>.md` beside this script's folder. An area with no file prints nothing
# and exits 1, naming the areas there are; no area given prints the areas and exits 2.
set -uo pipefail
REFS="$(cd "$(dirname "${BASH_SOURCE[0]}")/../references" && pwd)"
areas() { for f in "$REFS"/*.md; do b="$(basename "$f" .md)"; [[ -f "$f" ]] && printf '%s ' "$b"; done; echo; }
if [[ $# == 0 ]]; then echo "usage: guides.sh <area> ...; areas: $(areas)" >&2; exit 2; fi
for a in "$@"; do
  [[ "$a" =~ ^[a-z0-9][a-z0-9_-]*$ && -f "$REFS/$a.md" ]] || { echo "no guide for '$a'; areas: $(areas)" >&2; exit 1; }
done
first=1
for a in "$@"; do
  [[ $first == 1 ]] || echo
  first=0
  cat "$REFS/$a.md"
done
