#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["pyyaml==6.0.3"]
# ///
"""Check WHAT THE SKILL MAKES, as the skill's `## Out` says it.

Usage (the first line runs it through uv, which fetches the pinned Python):
    check_OUTPUT.py <reply file> [<input>=<value> ...]    hold a reply, and the files it names, to rules.json
    check_OUTPUT.py --hook                                the same for the reply in a Stop hook's JSON, on stdin

Prints a line per broken rule, `<rule> <where>: <what the rule says>. Fix: <its fix>`, both from rules.json, then
`FAILS: <n>`. Exits 0 at `FAILS: 0`, else 1. As a hook it exits 2 with those lines, which sends Claude back to fix
them, once; 1 while work the turn started is still running, so the hook stays for the next turn; else 0.
"""

import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

SKILL = Path(__file__).resolve().parents[1]  # the skill's folder, where its other files are


def broken(output: list[str], asks: list[str], inputs: dict[str, str]) -> list[tuple[str, object]]:
    """Find each rule the reply breaks: its id, and where.

    `output` is the reply's lines that give the output, and `asks` its `Missing:` and `Q<n>:` lines. With no output and
    something in `asks`, the skill stopped to ask, so only a rule about what it asks can break. A rule that needs an
    input is left out when `inputs` doesn't give it, as in a hook. A file that isn't there or can't be read is a broken
    rule, never an exception: a hook that crashes lets the reply through.
    """
    raise NotImplementedError


# ---- The same in every skill's check. ----

RULES = {rule["id"]: rule for rule in json.loads((SKILL / "rules.json").read_text(encoding="utf-8"))}
INPUTS = yaml.safe_load((SKILL / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)[1])["arguments"]
ASK = re.compile(r"Missing: [^:]+: \S.*|Q\d+: .+ Pick: \S.*")
TOOK = re.compile(r"Took: .+ Why: \S.*")  # a default the skill took, beside its output


def check(reply: str, inputs: dict[str, str]) -> list[str]:
    """Hold a reply to the rules; gives a line per broken one."""
    lines = [line.rstrip() for line in reply.splitlines() if line.strip()]
    asks = [line for line in lines if ASK.fullmatch(line)]
    output = [line for line in lines if not ASK.fullmatch(line) and not TOOK.fullmatch(line)]
    return [
        f"{rule} {where}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}"
        for rule, where in broken(output, asks, inputs)
    ]


def hook(given: dict[str, Any]) -> int:
    """Check the reply a Stop hook is given; gives the exit code."""
    if given.get("stop_hook_active"):  # it was sent back once already
        return 0
    if any(
        task["type"] == "subagent" or Path(__file__).name in task.get("command", "")
        for task in given.get("background_tasks", [])
    ):
        return 1
    lines = check(given.get("last_assistant_message") or "", {})
    if not lines:
        return 0
    told = "\n".join([*lines, f"FAILS: {len(lines)}", "Reply again as `## Out` says, and with nothing else."]) + "\n"
    sys.stdout.write(told)  # with nothing on stdout, some words on stderr read as a missing script
    sys.stderr.write(told)
    return 2


def main(argv: list[str]) -> int:
    """Check a reply file, or with --hook the hook's input; gives the exit code."""
    if argv == ["--hook"]:
        return hook(json.load(sys.stdin))
    given = dict(pair.partition("=")[::2] for pair in argv[1:])
    unusable = [pair for pair in argv[1:] if "=" not in pair or pair.partition("=")[0] not in INPUTS]
    if not argv or not Path(argv[0]).is_file() or unusable:
        sys.stdout.write(f"give a reply file, then <input>=<value> for any of: {', '.join(INPUTS) or 'none'}\n")
        return 1
    inputs = {name: value for name, value in given.items() if value}
    lines = check(Path(argv[0]).read_text(encoding="utf-8"), inputs)
    sys.stdout.write("".join(f"{line}\n" for line in lines) + f"FAILS: {len(lines)}\n")
    return int(bool(lines))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
