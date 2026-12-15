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
`FAILS: <n>`. Exits 0 at `FAILS: 0`, else 1.
"""

import argparse
import sys
from pathlib import Path
from typing import Any

from check_sort import fail, load

READS = ("output", "inputs", "steps")


def says(entry: dict[str, Any]) -> bool:
    """Tell whether an entry says a rule and what it reads, or why its unit holds none."""
    words = entry.get("none", entry.get("rule"))
    return isinstance(words, str) and bool(words.strip()) and ("none" in entry or entry.get("reads") in READS)


def check(sources: Path) -> list[str]:
    """Hold the rules to the units; gives a line per unit that isn't covered, then per rule whose line isn't in it."""
    units, path = load(sources / "old-units.json"), sources / "old-rules.json"
    entries = load(path) if path.exists() else []
    if not (isinstance(entries, list) and all(isinstance(entry, dict) for entry in entries)):
        return [fail("S4", f"{path} isn't a JSON list of rules")]
    said: dict[str, list[bool]] = {unit["unit"]: [] for unit in units}
    misplaced = []
    for entry in entries:
        name, line = str(entry.get("unit")), entry.get("line")
        said.setdefault(name, []).append(says(entry))
        spans = [range(unit["from"], unit["to"] + 1) for unit in units if unit["unit"] == name]
        if "none" not in entry and not any(line in span for span in spans):
            misplaced.append(fail("S5", f"{name} line {line}"))
    return [fail("S4", name) for name, each in said.items() if not (each and all(each))] + misplaced


def main(argv: list[str] | None = None) -> int:
    """Check the folder named on the command line and print the lines; 0 when no rule is broken, else 1."""
    parser = argparse.ArgumentParser(description="Check the rules read in an old skill's scripts.")
    parser.add_argument("sources", type=Path, help="the folder holding old-units.json and old-rules.json")
    args = parser.parse_args(argv)
    fails = check(args.sources)
    sys.stdout.write("".join(f"{line}\n" for line in fails) + f"FAILS: {len(fails)}\n")
    return int(bool(fails))


if __name__ == "__main__":
    sys.exit(main())
