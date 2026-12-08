#!/usr/bin/env python3
"""Read a session's transcript.jsonl (claude -p --output-format stream-json --verbose), subagents' calls included.

  python3 transcript.py result <transcript.jsonl>   prints the session's result event as JSON ({} when none)

calls(path) returns its tool calls in the order they were made, as (tool name, input dict) pairs.
opened(path, needle) is True when a call read, searched or ran something naming `needle`: any tool call whose input
holds it.
cost(path) is the session's cost in dollars as its result event reports it, 0.0 when none.
"""
import json
import sys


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


def calls(path):
    out = []
    for d in _lines(path):
        content = (d.get("message") or {}).get("content")
        if d.get("type") != "assistant" or not isinstance(content, list):
            continue
        for c in content:
            if isinstance(c, dict) and c.get("type") == "tool_use":
                out.append((c.get("name", ""), c.get("input") or {}))
    return out


def opened(path, needle):
    return any(needle in json.dumps(inp) for _, inp in calls(path))


def cost(path):
    try:
        return float(result(path).get("total_cost_usd") or 0.0)
    except (TypeError, ValueError):
        return 0.0


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "result":
        print(__doc__)
        sys.exit(2)
    print(json.dumps(result(sys.argv[2])))
