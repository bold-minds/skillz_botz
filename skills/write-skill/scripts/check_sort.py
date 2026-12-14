#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# ///
"""Check write-skill's rulings and, with --written, the skill written from them.

Usage (the first line runs it through uv, which fetches the pinned Python):
    check_sort.py <sources>                    every row has a ruling
    check_sort.py <sources> --written <out>    that, and the written skill holds what the rulings point at:
                                               a teach row's line in the file its ruling names, else SKILL.md,
                                               a check row's rule in rules.json, each reference named in SKILL.md,
                                               and SKILL.md's name and four sections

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
SECTIONS = ["## In", "## Out", "## Think", "## Act"]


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


def lines_of(path: Path) -> list[str] | None:
    """Read a file of the written skill.

    Returns:
        Its lines that hold something, in order, the space around each taken off, or None when it can't be read.

    """
    try:
        return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except OSError, ValueError:
        return None


def misshapen(out: Path, skill_md: list[str]) -> list[str]:
    """Hold SKILL.md to the shape every skill has.

    Returns:
        A line when its name isn't the folder's, and a line when its four sections aren't there, each once, in
        order; a section's heading inside fenced code doesn't count.

    """
    name = next((line.removeprefix("name:").strip() for line in skill_md if line.startswith("name:")), "")
    fails = [] if name == out.resolve().name else [fail("W5", out / "SKILL.md")]
    sections, fenced = [], False
    for line in skill_md:
        fenced ^= line.startswith(("```", "~~~"))
        sections += [line] if line in SECTIONS and not fenced else []
    return fails if sections == SECTIONS else [*fails, fail("W6", out / "SKILL.md")]


def unsorted(text: str, ruling: dict[str, Any]) -> str:
    """Find the sorting rule a row's ruling breaks.

    Returns:
        The rule's id, or nothing when the ruling breaks none.

    """
    goes_to, question = ruling.get("goes_to"), ruling.get("question")
    if goes_to not in GOES_TO:
        return "S2"
    asked = isinstance(question, str) and QUESTION.fullmatch(question)
    return "S3" if goes_to == "drop" and not text.startswith("#") and not asked else ""


def named(row: dict[str, str]) -> str:
    """Name a row in a line.

    Returns:
        Its id and its text.

    """
    return f"{row['id']} {json.dumps(row['text'], ensure_ascii=False)}"


def unwritten(out: Path, ruled: list[tuple[dict[str, str], dict[str, Any]]]) -> list[str]:
    """Hold the written skill to the rulings, each paired with its row.

    Returns:
        A line when SKILL.md can't be read; else a line per teach row whose file doesn't hold its line, per check
        row whose rule rules.json doesn't hold, per reference file SKILL.md doesn't name, and for SKILL.md's shape.

    """
    skill_md = lines_of(out / "SKILL.md")
    if skill_md is None:
        return [fail("W1", out / "SKILL.md")]
    rules = load(out / "rules.json")
    ids = {rule.get("id") for rule in rules if isinstance(rule, dict)} if isinstance(rules, list) else set()
    fails, references = [], set()
    for row, ruling in ruled:
        file, line = str(ruling.get("file", "SKILL.md")), ruling.get("line")
        if ruling.get("goes_to") == "teach":
            references.add(file)
            if not (isinstance(line, str) and line.strip() in (lines_of(out / file) or ())):
                fails.append(fail("W2", named(row)))
        elif ruling.get("goes_to") == "check" and ruling.get("rule") not in ids:
            fails.append(fail("W3", named(row)))
    unnamed = [file for file in sorted(references - {"SKILL.md"}) if not any(file in line for line in skill_md)]
    return fails + [fail("W4", file) for file in unnamed] + misshapen(out, skill_md)


def check(sources: Path, out: Path | None) -> tuple[list[str], list[str]]:
    """Hold the rulings to the rows and, given the skill's folder, the written skill to the rulings.

    Returns:
        A line per broken rule, and the dropped rows' questions.

    """
    rows, rulings = load(sources / "sentences.json"), load(sources / "rulings.json")
    for found, kind, name in ((rows, list, "sentences.json"), (rulings, dict, "rulings.json")):
        if not isinstance(found, kind):
            return [fail("S1", sources / name)], []
    ruled = [(row, ruling if isinstance(ruling := rulings.get(row["id"]), dict) else {}) for row in rows]
    fails = [fail(rule, named(row)) for row, ruling in ruled if (rule := unsorted(row["text"], ruling))]
    fails += unwritten(out, ruled) if out else []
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
