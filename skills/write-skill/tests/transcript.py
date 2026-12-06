#!/usr/bin/env python3
"""Read a session's transcript.jsonl (claude -p --output-format stream-json --verbose), subagents' calls included.

  python3 transcript.py result <transcript.jsonl>   prints the session's result event as JSON ({} when none)

calls(path) returns its tool calls in the order they were made: ("bash", command, output) for each Bash call and
("edit", file path, "") for each Write, Edit or MultiEdit; a refused or failed call has its error as output.
"""
import json
import sys

EDITS = {"Write", "Edit", "MultiEdit"}


def _lines(path):
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    yield json.loads(line)
                except ValueError:
                    continue
    except OSError:
        return


def result(path):
    found = {}
    for d in _lines(path):
        if d.get("type") == "result":
            found = d
    return found


def _text(content):
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content if isinstance(c, dict))
    return content if isinstance(content, str) else ""


def calls(path):
    order, by_id = [], {}
    for d in _lines(path):
        content = (d.get("message") or {}).get("content")
        if d.get("type") not in ("assistant", "user") or not isinstance(content, list):
            continue
        for c in content:
            if c.get("type") == "tool_use" and c.get("name") == "Bash":
                by_id[c.get("id")] = ["bash", (c.get("input") or {}).get("command", ""), ""]
                order.append(by_id[c.get("id")])
            elif c.get("type") == "tool_use" and c.get("name") in EDITS:
                order.append(["edit", (c.get("input") or {}).get("file_path", ""), ""])
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in by_id:
                by_id[c["tool_use_id"]][2] = _text(c.get("content"))
    return [tuple(x) for x in order]


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "result":
        print(__doc__)
        sys.exit(2)
    print(json.dumps(result(sys.argv[2])))
