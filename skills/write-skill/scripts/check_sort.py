#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# ///
"""Check write-skill's rulings and, with --written, the skill written from them.

Usage (the first line runs it through uv, which fetches the pinned Python):
    check_sort.py <sources>                    every row has a ruling
    check_sort.py <sources> --written <out>    that, and the written skill holds what the rulings point at:
                                               a teach row's line in SKILL.md or the reference its ruling names,
                                               a check row's rule in rules.json, each reference named in SKILL.md

<sources>/sentences.json holds the rows, as tools/list_rules.py listed them, and <sources>/rulings.json a ruling for
each row's id; <out> is the skill's folder. Prints a line per broken rule, `<rule> <where>: <what the rule says>.
Fix: <its fix>`, both from rules.json. With none broken, prints each dropped row's question as `Q<n>: <question>`.
Then prints `FAILS: <n>`. Exits 0 at `FAILS: 0`, else 1.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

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


def load(path: Path) -> Any:  # ruff: ignore[any-type]: whatever JSON the file holds
    """Read a JSON file.

    Returns:
        What it holds, or None when it can't be read.

    """
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None


def lines_of(path: Path) -> set[str] | None:
    """Read a file of the written skill.

    Returns:
        Its lines that hold something, the space around each taken off, or None when it can't be read.

    """
    try:
        return {line.strip() for line in path.read_text(encoding="utf-8").splitlines()} - {""}
    except OSError, ValueError:
        return None


def broken(text: str, ruling: dict[str, Any], written: tuple[Path, set[object]] | None) -> str:
    """Find the rule a row's ruling breaks; `written` is the skill's folder and its rules.json's ids, when checked.

    Returns:
        The rule's id, or nothing when the ruling breaks none.

    """
    goes_to, question, line = ruling.get("goes_to"), ruling.get("question"), ruling.get("line")
    if goes_to not in GOES_TO:
        return "S2"
    asked = isinstance(question, str) and QUESTION.fullmatch(question)
    if goes_to == "drop" and not text.startswith("#") and not asked:
        return "S3"
    if written and goes_to == "teach":
        held = lines_of(written[0] / str(ruling.get("file", "SKILL.md"))) or set()
        return "" if isinstance(line, str) and line.strip() in held else "W2"
    if written and goes_to == "check" and ruling.get("rule") not in written[1]:
        return "W3"
    return ""


def check(sources: Path, out: Path | None) -> tuple[list[str], list[str]]:
    """Hold the rulings to the rows and, given the skill's folder, the written skill to the rulings.

    Returns:
        A line per broken rule, and the dropped rows' questions.

    """
    rows, rulings = load(sources / "sentences.json"), load(sources / "rulings.json")
    for found, kind, name in ((rows, list, "sentences.json"), (rulings, dict, "rulings.json")):
        if not isinstance(found, kind):
            return [fail("S1", sources / name)], []
    fails = []
    written = None
    skill_md = lines_of(out / "SKILL.md") if out else set()
    if skill_md is None:
        fails.append(fail("W1", out / "SKILL.md"))
    elif out:
        rules = load(out / "rules.json")
        written = (out, {rule.get("id") for rule in rules if isinstance(rule, dict)} if rules else set())
    ruled = [(row, rulings[row["id"]] if isinstance(rulings.get(row["id"]), dict) else {}) for row in rows]
    for row, ruling in ruled:
        rule = broken(row["text"], ruling, written)
        if rule:
            fails.append(fail(rule, f"{row['id']} {json.dumps(row['text'], ensure_ascii=False)}"))
    if written and skill_md:
        named = {str(ruling["file"]) for _, ruling in ruled if ruling.get("goes_to") == "teach" and "file" in ruling}
        unnamed = [name for name in sorted(named - {"SKILL.md"}) if not any(name in line for line in skill_md)]
        fails += [fail("W4", name) for name in unnamed]
    asked = [ruling["question"] for _, ruling in ruled if ruling.get("goes_to") == "drop" and "question" in ruling]
    return fails, [f"Q{number}: {question}" for number, question in enumerate(asked, 1)]


def main(argv: list[str] | None = None) -> int:
    """Run the check on the folders named on the command line and print its lines.

    Returns:
        0 when no rule is broken, else 1.

    """
    parser = argparse.ArgumentParser(description="Check write-skill's rulings, and the skill written from them.")
    parser.add_argument("sources", type=Path, help="the folder holding sentences.json and rulings.json")
    parser.add_argument("--written", type=Path, metavar="OUT", help="the skill's folder, to check what was written too")
    args = parser.parse_args(argv)
    fails, questions = check(args.sources, args.written)
    sys.stdout.write("".join(f"{line}\n" for line in fails or questions) + f"FAILS: {len(fails)}\n")
    return int(bool(fails))


if __name__ == "__main__":
    sys.exit(main())
