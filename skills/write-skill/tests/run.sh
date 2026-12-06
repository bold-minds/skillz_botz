#!/usr/bin/env bash
# write-skill's tests: the unit test first (no model, under a second), then each model case as TRIALS trials
# per arm, everything at once. Arms: `new`, write-skill as it is now, run every time; `baseline`, write-skill as
# frozen in baseline/ (with the check-work skill it used), run only to compare versions. Every trial reads only frozen files from its case folder,
# runs pinned models in sessions with no user settings, plugins, hooks or MCP servers, and is graded by
# grade.py against frozen right answers; time is reported, not graded. A session past its case's timeout_s is
# killed as hung. A case passes only when every trial passes.
# A session has every tool, as a caller's agent does, inside a jail (bwrap) where only its trial folder can be
# written: a refused command would test the harness, not the skill. Its tool calls are kept in reply.jsonl.
# When write-skill writes a skill but doesn't run it on the case, the harness runs it once, in the trial's
# time, so both arms are judged on the written skill's output.
#
# Usage: run.sh <results folder> [trials, default 3] [arm: new|baseline|both, default new] [case ...]
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL="${MODEL:-claude-opus-5-5}"           # runs write-skill
RUN_MODEL="${RUN_MODEL:-claude-sonnet-5-5}" # runs a written skill, when write-skill didn't
SKILL_CREATOR_SHA="c82f95bc9d46711013adb11f692bcd915f559ce0"   # anthropics/skills, pinned

OUT="$(mkdir -p "$1" && cd "$1" && pwd)"; TRIALS="${2:-3}"; ARM="${3:-new}"
shift; shift || true; shift || true
CASES=("$@"); [[ ${#CASES[@]} == 0 ]] && CASES=($(ls "$HERE/cases"))
ARMS=(new baseline); [[ "$ARM" != both ]] && ARMS=("$ARM")

unit="$(cd "$HERE" && python3 -m unittest discover -s . -p 'test_*.py' 2>&1 | tail -1)"
echo "unit: $unit"; [[ "$unit" == "OK" ]] || exit 1

SC="$HERE/.cache/skill-creator.SKILL.md"
[[ -s "$SC" ]] || { mkdir -p "$HERE/.cache"; curl -sfL -o "$SC" \
  "https://raw.githubusercontent.com/anthropics/skills/$SKILL_CREATOR_SHA/skills/skill-creator/SKILL.md" || exit 1; }

session() { # <folder> <model> <prompt> <result file> <timeout>: every tool, in a jail where only the folder is
  # writable; the tool calls go to <result file>.jsonl, the result to <result file>
  timeout "$5" bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs "$HOME/.claude" \
     --ro-bind "$HOME/.claude/.credentials.json" "$HOME/.claude/.credentials.json" \
     --ro-bind "$HOME/.claude.json" "$HOME/.claude.json" --bind "$1" "$1" --chdir "$1" --die-with-parent \
     claude -p "$3" --model "$2" \
     --setting-sources project --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
     --permission-mode bypassPermissions --output-format stream-json --verbose --no-session-persistence \
     > "${4%.json}.jsonl" 2> "${4%.json}.err"
  python3 "$HERE/transcript.py" result "${4%.json}.jsonl" > "$4"
}

trial() { # <arm> <case> <trial folder>
  local arm="$1" cdir="$HERE/cases/$2" dir="$3"
  local limit; limit="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["timeout_s"])' "$cdir/expect.json")"
  rm -rf "$dir"; mkdir -p "$dir/skill" "$dir/run/out" "$dir/write-skill"
  cp -r "$cdir/." "$dir/"; rm -f "$dir/expect.json"
  cp "$SC" "$dir/skill-creator.SKILL.md"
  local prompt; prompt="$(cat "$dir/prompt.md")"
  if [[ "$arm" == new ]]; then
    cp "$HERE/../SKILL.md" "$dir/write-skill/"; cp -r "$HERE/../scripts" "$dir/write-skill/"
  else
    cp "$HERE/baseline/write-skill.SKILL.md" "$dir/write-skill/SKILL.md"
    cp "$HERE/baseline/check-work.SKILL.md" "$dir/"
    prompt="$prompt
- The \`skillz:check-work\` skill: its full text is in \`check-work.SKILL.md\`."
  fi
  local start; start=$(date +%s.%N)
  session "$dir" "$MODEL" "$prompt" "$dir/reply.json" "$limit"
  local written; written="$(python3 -c '
import glob,json,os,sys
want=json.load(open(sys.argv[2])).get("skill")
s=sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(sys.argv[1]+"/skill/*/SKILL.md"))
print(want if want in s else (s[0] if s else ""))' "$dir" "$cdir/expect.json")"
  if [[ -n "$written" && -z "$(ls -A "$dir/run/out")" ]]; then
    session "$dir" "$RUN_MODEL" "Run the skill in \`skill/$written/SKILL.md\` as its caller's agent, step by step. Its inputs:
$(cat "$cdir/run.md")
Work only inside this folder. Nobody can answer questions during the run: return each one with your pick." "$dir/run.json" "$limit"
  fi
  local took; took=$(echo "$(date +%s.%N) - $start" | bc)
  python3 "$HERE/grade.py" "$cdir" "$dir" "$took" > "$dir/result.txt" 2>&1
  printf '%-9s %-28s %-8s %5.0fs  %s\n' "$arm" "$2" "$(basename "$dir")" "$took" "$(tail -1 "$dir/result.txt")"
}
export -f trial session; export HERE MODEL RUN_MODEL SC

for a in "${ARMS[@]}"; do for c in "${CASES[@]}"; do for n in $(seq 1 "$TRIALS"); do
  echo "$a $c $OUT/$a/$c/trial-$n"; done; done; done \
  | xargs -P 24 -L 1 bash -c 'trial "$0" "$1" "$2"' | sort

echo
for a in "${ARMS[@]}"; do for c in "${CASES[@]}"; do
  bad=$(grep -L '^FAILS: 0$' "$OUT/$a/$c"/trial-*/result.txt 2>/dev/null | wc -l)
  printf '%-9s %-28s %s\n' "$a" "$c" "$([[ $bad == 0 ]] && echo PASS || echo "FAIL ($bad of $TRIALS trials)")"
  [[ $a == baseline && $bad == 0 && $c != chaos-* ]] && echo "          the suite can't tell the old write-skill from the new on $c"
done; done
