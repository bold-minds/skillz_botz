#!/usr/bin/env bash
# Use runs: prove each rule of a reference by doing its tiny tasks twice, with the rules and without them.
# For each task in <skill folder>/references/tests/<area>/<task>/, a fresh session does the task TRIES times per arm, the same
# way (the same short prompt, the same tools):
#   with     the task and the rules the skill's own scripts/guides.sh prints for the area, in the prompt (never the whole skill)
#   without  the task alone
# Every session runs a pinned model with no user settings, plugins, hooks or MCP servers, every tool, inside a jail
# (bwrap) where only its trial folder can be written. Its tool calls are kept in transcript.jsonl. Then use_results.py
# grades each output with the task's own grade.py and prints a verdict for each task, the rules to cut, and the cost.
# It costs money: run it on a change, not in CI.
#
# Usage: use.sh <results folder> <skill folder> <area> [tries, default 1] [<task>[:<tries>] ...]
#   task: a use task's folder name (named for what it checks, e.g. wrapped-error-names-function); only these tasks
#   are run and graded, each with its own tries when `:<tries>` is given; none means every task.
#   A rule is cut only on 3 or more tries; run 3 before cutting.
#
# The loading check, once for a served skill: use.sh --load <results folder> <skill folder> <area>
#   Two sessions with the whole served skill (SKILL.md, scripts/, references/; the tasks left out), one doing the area's
#   first rule task in rule order, one the control, each told to do the skill's step that loads the rules before the
#   work. use_results.py --load then reads the transcripts: the guides script must have run with the area for the rule
#   task, and not for the control. Sessions go to <results folder>/load/<task>/try-1.
#
#   env MODEL (default claude-sonnet-5-5), BUDGET (dollars a session may spend, default 0.50), LIMIT (seconds, 300),
#   JAIL (the command that jails a session, default bwrap with the arguments below; tests set it to run a fake)
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL="${MODEL:-claude-sonnet-5-5}"; BUDGET="${BUDGET:-0.50}"; LIMIT="${LIMIT:-300}"
LOADMODE=0; [[ "${1:-}" == --load ]] && { LOADMODE=1; shift; }
OUT="$(mkdir -p "$1" && cd "$1" && pwd)"; SKILL="$(cd "$2" && pwd)"; AREA="$3"; TRIES="${4:-1}"
shift 4 2>/dev/null || shift $#
PICKED=("$@") # task names, each `<task>` or `<task>:<tries>`
NAME="$(basename "$SKILL")"; TASKS="$SKILL/references/tests/$AREA"
[[ -d "$TASKS" ]] || { echo "no use tasks in $TASKS"; exit 1; }

# the rules the with arm is given: what the skill's own guides script prints for the area
RULES=""
if [[ $LOADMODE == 0 ]]; then
  RULES="$(cd "$SKILL" && bash scripts/guides.sh "$AREA")" && [[ -n "$RULES" ]] || { echo "scripts/guides.sh $AREA printed nothing"; exit 1; }
  printf '%s\n' "$RULES" > "$OUT/rules.md"
fi

trial() { # <task> <arm> <try>   arm: with, without, or load (the whole skill)
  local task="$1" arm="$2" n="$3" dir
  if [[ "$arm" == load ]]; then dir="$OUT/load/$task/try-$n"; else dir="$OUT/$task/$arm/try-$n"; fi
  rm -rf "$dir"; mkdir -p "$dir/work"
  [[ -d "$TASKS/$task/files" ]] && cp -r "$TASKS/$task/files/." "$dir/work/"
  local prompt="Do this task in the folder \`work/\`. Nobody can answer questions during the run: choose and go on."
  if [[ "$arm" == with ]]; then
    prompt="$prompt Follow every rule below where it applies.

$RULES"
  elif [[ "$arm" == load ]]; then
    mkdir -p "$dir/skills"; cp -r "$SKILL" "$dir/skills/$NAME"; rm -rf "$dir/skills/$NAME/references/tests"
    prompt="$prompt The skill in \`skills/$NAME/SKILL.md\` is for work like this: do its step that loads the rules before the work, then the task; leave its other steps (branches, reports, checks) out."
  fi
  prompt="$prompt

$(cat "$TASKS/$task/prompt.md")"
  local jail=(bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs "$HOME/.claude"
     --ro-bind "$HOME/.claude/.credentials.json" "$HOME/.claude/.credentials.json"
     --ro-bind "$HOME/.claude.json" "$HOME/.claude.json" --bind "$dir" "$dir" --chdir "$dir" --die-with-parent)
  [[ -n "${JAIL:-}" ]] && jail=("$JAIL" --chdir "$dir")
  timeout "$LIMIT" "${jail[@]}" \
     claude -p "$prompt" --model "$MODEL" --max-budget-usd "$BUDGET" \
     --setting-sources project --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
     --permission-mode bypassPermissions --output-format stream-json --verbose --no-session-persistence \
     > "$dir/transcript.jsonl" 2> "$dir/reply.err"
  echo "done $task $arm try-$n"
}
export -f trial; export OUT SKILL AREA NAME TASKS MODEL BUDGET LIMIT RULES JAIL

if [[ $LOADMODE == 1 ]]; then
  # the area's first rule task (in rule order) and its control
  first="" ctl=""
  while read -r t r; do
    if [[ "$r" == none ]]; then [[ -z "$ctl" ]] && ctl="$t"; else [[ -z "$first" ]] && first="$t"; fi
  done < <(python3 "$HERE/use_results.py" --tasks "$SKILL" "$AREA")
  [[ -n "$first" && -n "$ctl" ]] || { echo "need a rule task and a control task in $TASKS"; exit 1; }
  rm -rf "$OUT/load"
  printf '%s load 1\n%s load 1\n' "$first" "$ctl" | xargs -P 2 -L 1 bash -c 'trial "$0" "$1" "$2"' | sort
  python3 "$HERE/use_results.py" --load "$OUT" "$SKILL" "$AREA"
  exit $?
fi

# the tasks to run, each with its tries: `<task> <tries>`
if [[ ${#PICKED[@]} == 0 ]]; then
  python3 "$HERE/use_results.py" --tasks "$SKILL" "$AREA" | while read -r t _; do echo "$t $TRIES"; done
else
  for p in "${PICKED[@]}"; do echo "${p%%:*} $([[ "$p" == *:* ]] && echo "${p#*:}" || echo "$TRIES")"; done
fi > "$OUT/tasks.txt"
while read -r t k; do
  [[ -d "$TASKS/$t" && "$k" =~ ^[0-9]+$ ]] || { echo "no task $t with tries $k in $TASKS"; exit 1; }
done < "$OUT/tasks.txt" || exit 1
while read -r t k; do
  for a in with without; do for n in $(seq 1 "$k"); do echo "$t $a $n"; done; done
done < "$OUT/tasks.txt" | xargs -P 6 -L 1 bash -c 'trial "$0" "$1" "$2"' | sort

python3 "$HERE/use_results.py" "$OUT" "$SKILL" "$AREA" $(cut -d' ' -f1 "$OUT/tasks.txt")
