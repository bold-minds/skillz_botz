# Copyright 2026 Bold Minds
"""Code that write-skill's checks share: reading a JSON file, and printing the rules from rules.json that broke."""

import json
import re
import sys
from pathlib import Path
from typing import Any

RULES = {
    rule["id"]: rule
    for rule in json.loads((Path(__file__).resolve().parents[1] / "rules.json").read_text(encoding="utf-8"))
}

# the last line of a written skill's own check, which an old script the skill keeps doesn't have
ENDS = re.compile(r"^\s*sys\.exit\(skill_check\.main\(__file__, broken\)\)$", re.MULTILINE)


def load(path: Path) -> Any:  # ruff: ignore[any-type]: whatever JSON the file contains
    """Read a JSON file; return None when it can't be read."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None


def fail(rule: str, where: object) -> str:
    """Build the line for a broken rule: its id, where it broke, what it says and its fix."""
    return f"{rule} {where}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}"


def report(lines: list[str], count: int | None) -> int:
    """Print a check's lines, then `FAILS: <count>`, the number of broken rules; return the exit code.

    The count is None, and isn't printed, when a file can't be read, because then there's no telling how much is
    broken, and call_skill.py would take a count of 1 as progress.
    """
    ends = [] if count is None else [f"FAILS: {count}"]
    sys.stdout.write("".join(f"{line}\n" for line in [*lines, *ends]))
    return int(count != 0)
