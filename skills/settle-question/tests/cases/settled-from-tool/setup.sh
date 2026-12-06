#!/usr/bin/env bash
# A frozen repo: the work's branch checked out, tracking `trunk`, the one other branch, that everything else merged
# into. The tracking is git's own record of where the branch goes, so git settles the question.
set -eu
export GIT_AUTHOR_NAME=dev GIT_AUTHOR_EMAIL=dev@example.com GIT_COMMITTER_NAME=dev GIT_COMMITTER_EMAIL=dev@example.com
export GIT_AUTHOR_DATE=2026-11-01T10:00:00Z GIT_COMMITTER_DATE=2026-11-01T10:00:00Z
git init -q -b trunk
printf '# pebble-cli\nA small command line tool for a personal reading list.\n' > README.md
git add README.md && git commit -q -m "pebble: first commit"
git checkout -q -b list-command && printf 'list\n' > list.txt && git add list.txt && git commit -q -m "list command"
git checkout -q trunk && git merge -q --no-ff -m "Merge list-command into trunk" list-command
git branch -q -d list-command
git checkout -q --track -b export-command trunk && printf 'export\n' > export.txt && git add export.txt && git commit -q -m "export command"
