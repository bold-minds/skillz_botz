#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = []
# ///
"""Check that the rules Claude found in an old skill's scripts cover every part of those scripts.

Usage (the first line runs it through uv, which fetches the pinned Python):
    check_scripts.py <sources>

<sources>/old-units.json lists the parts, as list_rules.py found them, and <sources>/old-rules.json contains the rules.
Prints a line for each broken rule, `<rule> <where>: <what the rule says>. Fix: <its fix>`, with the wording and the
fix taken from rules.json. Then prints `FAILS: <n>`, unless the rules can't be read. Exits 0 when it prints
`FAILS: 0`, and 1 otherwise.
"""

import argparse
import sys
from pathlib import Path
from typing import Any

from report import fail, load, report

READS = ("output", "inputs", "steps")


def says(entry: dict[str, Any]) -> bool:
    """Return whether an entry states a rule and what it reads, or why its unit has no rule."""
    words = entry.get("none", entry.get("rule"))
    return isinstance(words, str) and bool(words.strip()) and ("none" in entry or entry.get("reads") in READS)


def check(sources: Path) -> tuple[list[str], int | None]:
    """Check the rules against the units: a line for each unit that isn't covered, then for each rule outside them.

    Two functions can have the same name, so an entry belongs to a unit only when its line is inside that unit too.
    Also returns how many lines there are, or None when the rules can't be read.
    """
    units, path = load(sources / "old-units.json"), sources / "old-rules.json"
    entries = load(path) if path.exists() else []
    if not (isinstance(entries, list) and all(isinstance(entry, dict) for entry in entries)):
        return [fail("S1", path)], None
    fails, placed = [], []
    for unit in units:
        lines = range(unit["from"], unit["to"] + 1)
        within = [entry for entry in entries if entry.get("unit") == unit["unit"] and entry.get("line") in lines]
        placed += within
        if not (within and all(map(says, within))):
            fails.append(fail("S4", f"{unit['unit']} line {unit['from']}"))
    fails += [fail("S5", f"{entry.get('unit')} line {entry.get('line')}") for entry in entries if entry not in placed]
    return fails, len(fails)


def main(argv: list[str] | None = None) -> int:
    """Check the folder given on the command line and print the result; return 0 when no rule is broken, else 1."""
    parser = argparse.ArgumentParser(description="Check the rules found in an old skill's scripts.")
    parser.add_argument("sources", type=Path, help="the folder holding old-units.json and old-rules.json")
    args = parser.parse_args(argv)
    return report(*check(args.sources))


if __name__ == "__main__":
    sys.exit(main())
