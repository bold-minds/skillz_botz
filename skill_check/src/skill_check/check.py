# Copyright 2026 Bold Minds
"""Run a skill's check, on a reply file or as a Stop hook. The check supplies only its rules; this module does the rest.

A check is `scripts/check_<output>.py` in its skill's folder. It ends in `sys.exit(skill_check.main(__file__, broken))`
and can be called in two ways:
    check_<output>.py <reply file> [<input>=<value> ...]    check a reply, and the files it names, against rules.json
    check_<output>.py --hook                                do the same for the reply in a Stop hook's JSON, on stdin

It prints one line per broken rule, `<rule> <where>: <what the rule says>. Fix: <its fix>`, with the rule and the fix
taken from the skill's rules.json, then `FAILS: <n>`. It exits 0 at `FAILS: 0`, and 1 otherwise. As a hook it exits 2
with those lines, which sends Claude back to fix them, once; it also exits 2 with the error when the skill's own rules
crash. It exits 1 while work that the turn started is still running, so the hook stays in place for the next turn, and
0 otherwise.

Each skill writes its own `broken(output, asks, inputs)`, which returns each rule the reply breaks, as the rule's id and
where it broke. `asks` contains the reply's `Missing: <input>: <what>` and `Q<n>: <question> Pick: <pick>` lines.
`output` contains its other lines, including any question with no pick, but without blank lines, trailing spaces, or
`Took: <what>. Why: <why>` lines. If there is no output and `asks` isn't empty, the skill stopped to ask, so only a rule
about what it asks can break. A rule that needs an input is skipped when `inputs` doesn't include it, as in a hook.
"""

import json
import re
import sys
from dataclasses import dataclass
from functools import cached_property
from itertools import starmap
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

if TYPE_CHECKING:
    from collections.abc import Callable

    type Broken = Callable[[list[str], list[str], dict[str, str]], list[tuple[str, object]]]

ASK = re.compile(r"Missing: [^:]+: \S.*|Q\d+: .+ Pick: \S.*")
TOOK = re.compile(r"Took: .+ Why: \S.*")  # a default the skill chose, reported alongside its output


@dataclass
class Skill:
    """A skill as its check sees it, found from the check's path: its rules by id, and the names of its inputs."""

    script: Path

    @cached_property
    def rules(self) -> dict[str, dict[str, str]]:
        """Read rules.json."""
        listed = json.loads((self.script.parents[1] / "rules.json").read_text(encoding="utf-8"))
        return {rule["id"]: rule for rule in listed}

    @cached_property
    def inputs(self) -> list[str]:
        """Read the `arguments` in SKILL.md's frontmatter."""
        skill_md = (self.script.parents[1] / "SKILL.md").read_text(encoding="utf-8")
        return yaml.safe_load(skill_md.split("---\n", 2)[1])["arguments"]

    def line(self, rule: str, where: object) -> str:
        """Format the line for a broken rule."""
        return f"{rule} {where}: {self.rules[rule]['rule']}. Fix: {self.rules[rule]['fix']}"


def check(skill: Skill, broken: Broken, reply: str, inputs: dict[str, str]) -> list[str]:
    """Check a reply against the rules, and return a line for each broken one."""
    lines = [line.rstrip() for line in reply.splitlines() if line.strip()]
    asks = [line for line in lines if ASK.fullmatch(line)]
    output = [line for line in lines if not ASK.fullmatch(line) and not TOOK.fullmatch(line)]
    return list(starmap(skill.line, broken(output, asks, inputs)))


def hook(skill: Skill, broken: Broken, given: dict[str, Any]) -> int:
    """Check the reply that a Stop hook receives, and return the exit code."""
    if given.get("stop_hook_active"):  # the reply was already sent back once
        return 0
    if any(
        task["type"] == "subagent" or skill.script.name in task.get("command", "")
        for task in given.get("background_tasks", [])
    ):
        return 1
    try:
        lines = check(skill, broken, given.get("last_assistant_message") or "", {})
    except Exception as error:  # ruff: ignore[catch-exception-or-base-exception]: Claude Code lets a reply through when its hook crashes
        lines = [f"{skill.script.name} stopped on this reply: {error!r}"]
    if not lines:
        return 0
    told = "\n".join([*lines, f"FAILS: {len(lines)}", "Reply again as `## Out` says, and with nothing else."]) + "\n"
    sys.stdout.write(told)  # when stdout is empty, some text on stderr gets read as a missing script
    sys.stderr.write(told)
    return 2


def main(script: str, broken: Broken) -> int:
    """Run a skill's check, given its `__file__`, as the command line asks, and return the exit code."""
    skill, argv = Skill(Path(script).resolve()), sys.argv[1:]
    if argv == ["--hook"]:
        return hook(skill, broken, json.load(sys.stdin))
    given = dict(pair.partition("=")[::2] for pair in argv[1:])
    unusable = [pair for pair in argv[1:] if "=" not in pair or pair.partition("=")[0] not in skill.inputs]
    if not argv or not Path(argv[0]).is_file() or unusable:
        sys.stdout.write(f"give a reply file, then <input>=<value> for any of: {', '.join(skill.inputs) or 'none'}\n")
        return 1
    inputs = {name: value for name, value in given.items() if value}
    lines = check(skill, broken, Path(argv[0]).read_text(encoding="utf-8"), inputs)
    sys.stdout.write("".join(f"{line}\n" for line in lines) + f"FAILS: {len(lines)}\n")
    return int(bool(lines))
