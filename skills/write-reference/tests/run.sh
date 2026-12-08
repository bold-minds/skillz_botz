#!/usr/bin/env bash
# write-reference's tests: the unit tests first (no model), then each case as TRIALS trials, everything at once.
# Every trial reads only frozen files from its case folder (and the fixtures a case's expect.json `copy` names),
# runs a pinned model in a session with no user settings, plugins, hooks or MCP servers, and is graded by grade.py on
# what it returned, ran and left; time and cost are reported, not graded. A session past its case's timeout_s is
# killed as hung, and one past BUDGET dollars is stopped. A session has every tool, as a caller's agent does, inside a
# jail (bwrap) where only its trial folder can be written. Its tool calls are kept in transcript.jsonl. A case passes
# only when every trial passes. The cost of every session is summed at the end.
# There is no baseline arm: write-reference has no earlier version to fail.
#
# Use runs, which prove a written reference's rules, are scripts/use.sh: they cost money and run on the reference a
# caller gets, not here.
#
# Usage: run.sh <results folder> [trials, default 3] [case ...]
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL="$(cd "$HERE/.." && pwd)"
MODEL="${MODEL:-claude-sonnet-5-5}"; BUDGET="${BUDGET:-0.50}"

OUT="$(mkdir -p "$1" && cd "$1" && pwd)"; TRIALS="${2:-3}"
shift; shift || true
CASES=("$@"); [[ ${#CASES[@]} == 0 ]] && CASES=($(ls "$HERE/cases"))

unit="$(cd "$HERE" && python3 -m unittest discover -s . -p 'test_*.py' 2>&1 | tail -1)"
echo "unit: $unit"; [[ "$unit" == "OK" ]] || exit 1

trial() { # <case> <trial folder>
  local cdir="$HERE/cases/$1" dir="$2"
  local limit; limit="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["timeout_s"])' "$cdir/expect.json")"
  rm -rf "$dir"; mkdir -p "$dir/case" "$dir/skills/write-reference"
  [[ -d "$cdir/case" ]] && cp -r "$cdir/case/." "$dir/case/"
  python3 -c '
import json, os, shutil, sys
here, dst = sys.argv[1], sys.argv[2]
for src, to in json.load(open(os.path.join(here, "cases", sys.argv[3], "expect.json"))).get("copy", []):
    shutil.copytree(os.path.join(here, src), os.path.join(dst, to), dirs_exist_ok=True)
' "$HERE" "$dir" "$1"
  mkdir -p "$dir/case/work"
  cp "$SKILL/SKILL.md" "$dir/skills/write-reference/"; cp -r "$SKILL/scripts" "$SKILL/templates" "$dir/skills/write-reference/"
  rm -rf "$dir/skills/write-reference/scripts/__pycache__"
  local prompt="Do this by following the skill in \`skills/write-reference/SKILL.md\`, as the agent of the work that calls it. Nobody can answer questions during the run: return each one with your pick.

$(cat "$cdir/prompt.md")"
  local start; start=$(date +%s.%N)
  timeout "$limit" bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs "$HOME/.claude" \
     --ro-bind "$HOME/.claude/.credentials.json" "$HOME/.claude/.credentials.json" \
     --ro-bind "$HOME/.claude.json" "$HOME/.claude.json" --bind "$dir" "$dir" --chdir "$dir" --die-with-parent \
     claude -p "$prompt" --model "$MODEL" --max-budget-usd "$BUDGET" \
     --setting-sources project --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
     --permission-mode bypassPermissions --output-format stream-json --verbose --no-session-persistence \
     > "$dir/transcript.jsonl" 2> "$dir/reply.err"
  local took; took=$(echo "$(date +%s.%N) - $start" | bc)
  python3 "$HERE/grade.py" "$cdir" "$dir" "$took" > "$dir/result.txt" 2>&1
  printf '%-24s %-8s %5.0fs  %s\n' "$1" "$(basename "$dir")" "$took" "$(tail -1 "$dir/result.txt")"
}
export -f trial; export HERE SKILL MODEL BUDGET

for c in "${CASES[@]}"; do for n in $(seq 1 "$TRIALS"); do echo "$c $OUT/$c/trial-$n"; done; done \
  | xargs -P 12 -L 1 bash -c 'trial "$0" "$1"' | sort

echo
for c in "${CASES[@]}"; do
  bad=$(grep -L '^FAILS: 0$' "$OUT/$c"/trial-*/result.txt 2>/dev/null | wc -l)
  printf '%-24s %s\n' "$c" "$([[ $bad == 0 ]] && echo PASS || echo "FAIL ($bad of $TRIALS trials)")"
done
total=$(cat "$OUT"/*/trial-*/result.txt 2>/dev/null | sed -n 's/^INFO cost \$//p' | paste -sd+ | bc 2>/dev/null)
echo "cost: \$${total:-0}"
