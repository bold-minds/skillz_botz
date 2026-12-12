#!/usr/bin/env bash
# settle-question's tests: the unit test first (no model, under a second), then each case as TRIALS trials,
# everything at once, on settle-question as it is now. Every trial reads only frozen files from its case folder, runs a pinned model in a session with no user settings, plugins,
# hooks or MCP servers, and is graded by grade.py on what it returned, what it ran and what it left; time is
# reported, not graded. A session past its case's timeout_s is killed as hung. A case passes only when every trial
# passes.
# A session has every tool, as a caller's agent does, inside a jail (bwrap) where only its trial folder can be
# written: a refused command would test the harness, not the skill. Its tool calls are kept in transcript.jsonl.
#
# Usage: run.sh <results folder> [trials, default 3] [case ...]
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL="${MODEL:-claude-sonnet-5-5}"   # the model a caller's agent runs it on

OUT="$(mkdir -p "$1" && cd "$1" && pwd)"; TRIALS="${2:-3}"
shift; shift || true
CASES=("$@"); [[ ${#CASES[@]} == 0 ]] && CASES=($(ls "$HERE/cases"))

unit="$(cd "$HERE" && python3 -m unittest discover -s . -p 'test_*.py' 2>&1 | tail -1)"
echo "unit: $unit"; [[ "$unit" == "OK" ]] || exit 1

trial() { # <case> <trial folder>
  local cdir="$HERE/cases/$1" dir="$2"
  local limit; limit="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["timeout_s"])' "$cdir/expect.json")"
  rm -rf "$dir"; mkdir -p "$dir/settle-question"
  [[ -d "$cdir/case" ]] && cp -r "$cdir/case" "$dir/"
  [[ -f "$cdir/setup.sh" ]] && (mkdir -p "$dir/repo" && cd "$dir/repo" && bash "$cdir/setup.sh")
  cp "$HERE/../SKILL.md" "$dir/settle-question/"
  [[ -d "$HERE/../scripts" ]] && cp -r "$HERE/../scripts" "$dir/settle-question/"
  local prompt="Settle this question by following the skill in \`settle-question/SKILL.md\`, as the agent of the work that asks it. Nobody can answer questions during the run.

$(cat "$cdir/prompt.md")"
  local start; start=$(date +%s.%N)
  timeout "$limit" bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs "$HOME/.claude" \
     --ro-bind "$HOME/.claude/.credentials.json" "$HOME/.claude/.credentials.json" \
     --ro-bind "$HOME/.claude.json" "$HOME/.claude.json" --bind "$dir" "$dir" --chdir "$dir" --die-with-parent \
     claude -p "$prompt" --model "$MODEL" \
     --setting-sources project --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
     --permission-mode bypassPermissions --output-format stream-json --verbose --no-session-persistence \
     > "$dir/transcript.jsonl" 2> "$dir/reply.err"
  python3 "$HERE/transcript.py" result "$dir/transcript.jsonl" > "$dir/reply.json"
  local took; took=$(echo "$(date +%s.%N) - $start" | bc)
  python3 "$HERE/grade.py" "$cdir" "$dir" "$took" > "$dir/result.txt" 2>&1
  printf '%-22s %-8s %5.0fs  %s\n' "$1" "$(basename "$dir")" "$took" "$(tail -1 "$dir/result.txt")"
}
export -f trial; export HERE MODEL

for c in "${CASES[@]}"; do for n in $(seq 1 "$TRIALS"); do echo "$c $OUT/$c/trial-$n"; done; done \
  | xargs -P 24 -L 1 bash -c 'trial "$0" "$1"' | sort

echo
for c in "${CASES[@]}"; do
  bad=$(grep -L '^FAILS: 0$' "$OUT/$c"/trial-*/result.txt 2>/dev/null | wc -l)
  printf '%-22s %s\n' "$c" "$([[ $bad == 0 ]] && echo PASS || echo "FAIL ($bad of $TRIALS trials)")"
done
