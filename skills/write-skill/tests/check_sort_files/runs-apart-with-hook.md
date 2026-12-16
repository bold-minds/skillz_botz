---
name: name-branch
description: Name a git branch for a task.
arguments: [task]
model: haiku
effort: low
context: fork
background: false
hooks:
  Stop:
    - hooks:
        - type: command
          command: '"${CLAUDE_PLUGIN_ROOT}"/skills/name-branch/scripts/check_branch.py --hook'
          once: true
---

# Name branch

## In

| Input | What it must hold |
|---|---|
| `task` | A title and a few lines |

## Out

One line: the branch's name.

## Think

- Which type fits the task?

## Act

1. Check the task against `## In`.
2. Name a git branch for the task.
3. Run `${CLAUDE_SKILL_DIR}/scripts/check_branch.py <the file>` as it stands, never through `python`.
