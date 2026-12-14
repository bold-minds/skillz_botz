#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# ///
"""Check write-skill's rulings and, with --written, the skill written from them.

Usage (the first line runs it through uv, which fetches the pinned Python):
    check_sort.py <sources>                    every row has a ruling
    check_sort.py <sources> --written <out>    that, and <out>/SKILL.md holds every teach row's line

<sources>/sentences.json holds the rows, as tools/list_rules.py listed them, and <sources>/rulings.json a ruling for
each row's id; <out> is the skill's folder. Prints a line per broken rule, `<rule> <where>: <what the rule says>.
Fix: <its fix>`, both from rules.json, then `FAILS: <n>`. Exits 0 at `FAILS: 0`, else 1.
"""

import argparse
import json
import re
import sys
from pathlib import Path

RULES = {
    rule["id"]: rule
    for rule in json.loads((Path(__file__).resolve().parents[1] / "rules.json").read_text(encoding="utf-8"))
}
GOES_TO = ("teach", "check", "drop")
QUESTION = re.compile(r".+ Pick: \S.*")  # as tools/call_skill.py reads a question; one line, `.` stops at its end


def fail(rule: str, where: object) -> str:
    """Write a broken rule's line.

    Returns:
        The rule's id, where it broke, what it says and its fix.

    """
    return f"{rule} {where}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}"


def broken(ruling: object, held: set[str] | None) -> str:
    """Find the rule a row's ruling breaks; `held` is SKILL.md's lines, or None when SKILL.md isn't checked.

    Returns:
        The rule's id, or nothing when the ruling breaks none.

    """
    ruling = ruling if isinstance(ruling, dict) else {}
    goes_to, question, line = ruling.get("goes_to"), ruling.get("question"), ruling.get("line")
    if goes_to not in GOES_TO:
        return "S2"
    if goes_to == "drop" and not (isinstance(question, str) and QUESTION.fullmatch(question)):
        return "S3"
    if goes_to == "teach" and held is not None and not (isinstance(line, str) and line.strip() in held):
        return "W2"
    return ""


def check(sources: Path, skill_md: Path | None) -> list[str]:
    """Hold the rulings to the rows and, given SKILL.md, SKILL.md to the teach rows.

    Returns:
        A line per broken rule.

    """
    rows = json.loads((sources / "sentences.json").read_text(encoding="utf-8"))
    try:
        rulings = json.loads((sources / "rulings.json").read_text(encoding="utf-8"))
    except OSError, ValueError:
        rulings = None
    if not isinstance(rulings, dict):
        return [fail("S1", sources / "rulings.json")]
    fails, held = [], None
    if skill_md:
        try:
            held = {line.strip() for line in skill_md.read_text(encoding="utf-8").splitlines()} - {""}
        except OSError, ValueError:
            fails.append(fail("W1", skill_md))
    found = [(row, broken(rulings.get(row["id"]), held)) for row in rows]
    return fails + [
        fail(rule, f"{row['id']} {json.dumps(row['text'], ensure_ascii=False)}") for row, rule in found if rule
    ]


def main(argv: list[str] | None = None) -> int:
    """Run the check on the folders named on the command line and print its lines.

    Returns:
        0 when no rule is broken, else 1.

    """
    parser = argparse.ArgumentParser(description="Check write-skill's rulings, and the skill written from them.")
    parser.add_argument("sources", type=Path, help="the folder holding sentences.json and rulings.json")
    parser.add_argument("--written", type=Path, metavar="OUT", help="the skill's folder, to check its SKILL.md too")
    args = parser.parse_args(argv)
    fails = check(args.sources, args.written / "SKILL.md" if args.written else None)
    sys.stdout.write("".join(f"{line}\n" for line in fails) + f"FAILS: {len(fails)}\n")
    return int(bool(fails))


if __name__ == "__main__":
    sys.exit(main())
