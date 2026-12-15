#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["markdown-it-py==4.3.0", "pyyaml==6.0.3"]
# ///
"""Check that the rules Claude read in an old skill's scripts cover every part of them.

Usage (the first line runs it through uv, which fetches the pinned Python and packages):
    check_scripts.py <sources>

<sources>/old-units.json holds the parts, as tools/list_rules.py listed them, and <sources>/old-rules.json the rules.
Prints a line per broken rule, `<rule> <where>: <what the rule says>. Fix: <its fix>`, both from rules.json, then
`FAILS: <n>`, unless the rules can't be read. Exits 0 at `FAILS: 0`, else 1.
"""

import argparse
import sys
from pathlib import Path
from typing import Any

from check_sort import fail, load, report

READS = ("output", "inputs", "steps")


def says(entry: dict[str, Any]) -> bool:
    """Tell whether an entry says a rule and what it reads, or why its unit holds none."""
    words = entry.get("none", entry.get("rule"))
    return isinstance(words, str) and bool(words.strip()) and ("none" in entry or entry.get("reads") in READS)


def check(sources: Path) -> list[str]:
    """Hold the rules to the units; gives a line per unit that isn't covered, then per rule whose line isn't in one.

    Two functions may share a name, so an entry is a unit's when its line is in it too.
    """
    units, path = load(sources / "old-units.json"), sources / "old-rules.json"
    entries = load(path) if path.exists() else []
    if not (isinstance(entries, list) and all(isinstance(entry, dict) for entry in entries)):
        return [fail("S1", path)]
    fails, placed = [], []
    for unit in units:
        lines = range(unit["from"], unit["to"] + 1)
        within = [entry for entry in entries if entry.get("unit") == unit["unit"] and entry.get("line") in lines]
        placed += within
        if not (within and all(map(says, within))):
            fails.append(fail("S4", f"{unit['unit']} line {unit['from']}"))
    return fails + [fail("S5", f"{e.get('unit')} line {e.get('line')}") for e in entries if e not in placed]


def main(argv: list[str] | None = None) -> int:
    """Check the folder named on the command line and print the lines; 0 when no rule is broken, else 1."""
    parser = argparse.ArgumentParser(description="Check the rules read in an old skill's scripts.")
    parser.add_argument("sources", type=Path, help="the folder holding old-units.json and old-rules.json")
    args = parser.parse_args(argv)
    return report(check(args.sources))


if __name__ == "__main__":
    sys.exit(main())
