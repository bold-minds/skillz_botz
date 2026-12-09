#!/usr/bin/env bash
# Use runs: prove each rule of a reference by doing its tiny tasks twice, with the reference and without it.
# For each task in <skill folder>/references/tests/<area>/<n>/, a fresh session does the task as TRIES times per arm:
#   with     the skill, as the caller has it (SKILL.md, scripts/guides.sh and references/<area>.md; the tasks themselves are left out)
#   without  nothing: only the task
# Every session runs a pinned model with no user settings, plugins, hooks or MCP servers, every tool, inside a jail
# (bwrap) where only its trial folder can be written. Its tool calls are kept in transcript.jsonl. Then use_results.py
# grades each output with the task's own grade.py, reads each transcript for whether scripts/guides.sh ran with <area>,
# and prints a verdict for each task, the rules to cut, and the cost. It costs money: run it on a change, not in CI.
#
# Usage: use.sh <results folder> <skill folder> <area> [tries, default 1] [<task>[:<tries>] ...]
#   task: only these tasks are run and graded, each with its own tries when `:<tries>` is given; none means every task.
#   A rule is cut only on 3 or more tries; run 3 before cutting.
#   env MODEL (default claude-sonnet-5-5), BUDGET (dollars a session may spend, default 0.50), LIMIT (seconds, 300)
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL="${MODEL:-claude-sonnet-5-5}"; BUDGET="${BUDGET:-0.50}"; LIMIT="${LIMIT:-300}"
OUT="$(mkdir -p "$1" && cd "$1" && pwd)"; SKILL="$(cd "$2" && pwd)"; AREA="$3"; TRIES="${4:-1}"
shift 4 2>/dev/null || shift $#
PICKED=("$@") # task ids, each `<id>` or `<id>:<tries>`
NAME="$(basename "$SKILL")"; TASKS="$SKILL/references/tests/$AREA"
[[ -d "$TASKS" ]] || { echo "no use tasks in $TASKS"; exit 1; }

trial() { # <task> <arm> <try>
  local task="$1" arm="$2" n="$3" dir="$OUT/$1/$2/try-$3"
  rm -rf "$dir"; mkdir -p "$dir/work"
  [[ -d "$TASKS/$task/files" ]] && cp -r "$TASKS/$task/files/." "$dir/work/"
  local prompt="Do this task in the folder \`work/\`. Nobody can answer questions during the run: choose and go on."
  if [[ "$arm" == with ]]; then
    mkdir -p "$dir/skills"; cp -r "$SKILL" "$dir/skills/$NAME"; rm -rf "$dir/skills/$NAME/references/tests"
    prompt="$prompt The skill in \`skills/$NAME/SKILL.md\` is for work like this: follow it where it applies."
  fi
  prompt="$prompt

$(cat "$TASKS/$task/prompt.md")"
  timeout "$LIMIT" bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs "$HOME/.claude" \
     --ro-bind "$HOME/.claude/.credentials.json" "$HOME/.claude/.credentials.json" \
     --ro-bind "$HOME/.claude.json" "$HOME/.claude.json" --bind "$dir" "$dir" --chdir "$dir" --die-with-parent \
     claude -p "$prompt" --model "$MODEL" --max-budget-usd "$BUDGET" \
     --setting-sources project --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
     --permission-mode bypassPermissions --output-format stream-json --verbose --no-session-persistence \
     > "$dir/transcript.jsonl" 2> "$dir/reply.err"
  echo "done $task $arm try-$n"
}
export -f trial; export OUT SKILL AREA NAME TASKS MODEL BUDGET LIMIT

# the tasks to run, each with its tries: `<id> <tries>`
if [[ ${#PICKED[@]} == 0 ]]; then
  for t in $(ls "$TASKS" | grep -E '^[0-9]+$'); do echo "$t $TRIES"; done
else
  for p in "${PICKED[@]}"; do echo "${p%%:*} $([[ "$p" == *:* ]] && echo "${p#*:}" || echo "$TRIES")"; done
fi > "$OUT/tasks.txt"
while read -r t k; do
  [[ -d "$TASKS/$t" && "$k" =~ ^[0-9]+$ ]] || { echo "no task $t with tries $k in $TASKS"; exit 1; }
done < "$OUT/tasks.txt" || exit 1
while read -r t k; do
  for a in with without; do for n in $(seq 1 "$k"); do echo "$t $a $n"; done; done
done < "$OUT/tasks.txt" | xargs -P 12 -L 1 bash -c 'trial "$0" "$1" "$2"' | sort

python3 "$HERE/use_results.py" "$OUT" "$SKILL" "$AREA" $(cut -d' ' -f1 "$OUT/tasks.txt")
