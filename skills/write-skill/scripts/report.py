# Copyright 2026 Bold Minds
"""What write-skill's checks share: how they read a JSON file, and how they print the broken rules of rules.json."""

import json
import re
import sys
from pathlib import Path
from typing import Any

RULES = {
    rule["id"]: rule
    for rule in json.loads((Path(__file__).resolve().parents[1] / "rules.json").read_text(encoding="utf-8"))
}

# how a written skill's own check ends, which an old script it keeps doesn't
ENDS = re.compile(r"^\s*sys\.exit\(skill_check\.main\(__file__, broken\)\)$", re.MULTILINE)


def load(path: Path) -> Any:  # ruff: ignore[any-type]: whatever JSON the file holds
    """Read a JSON file; None when it can't be read."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None


def fail(rule: str, where: object) -> str:
    """Write a broken rule's line: its id, where it broke, what it says and its fix."""
    return f"{rule} {where}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}"


def report(lines: list[str], count: int | None) -> int:
    """Print a check's lines, then `FAILS: <count>`, how many rules are broken; gives the exit code.

    The count is None, and isn't printed, when a file can't be read, since that hides how much is broken:
    call_skill.py would take a 1 for progress.
    """
    ends = [] if count is None else [f"FAILS: {count}"]
    sys.stdout.write("".join(f"{line}\n" for line in [*lines, *ends]))
    return int(count != 0)
