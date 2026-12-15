#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["markdown-it-py==4.3.0", "pyyaml==6.0.3"]
# ///
"""Check write-skill's rulings and, with --written, the skill written from them.

Usage (the first line runs it through uv, which fetches the pinned Python and packages):
    check_sort.py <sources>                    every row has a ruling, and the settings are there
    check_sort.py <sources> --written <out>    that, and the written skill holds what the rulings point at:
                                               a teach row's line in the file its ruling names, else SKILL.md,
                                               a check row's rule in rules.json, each reference named in SKILL.md,
                                               each old file that is kept, nothing for a dropped row, and
                                               SKILL.md's frontmatter, hook, title and sections

<sources>/sentences.json holds the rows, as tools/list_rules.py listed them, and <sources>/rulings.json a ruling for
each row's id and, under `settings`, the skill's model and effort; <out> is the skill's folder, in its plugin. Prints
a line per broken rule, `<rule> <where>: <what the rule says>. Fix: <its fix>`, both from rules.json. With none
broken, writes every dropped row to <sources>/dropped.md, with its question, under the reason it was dropped for, and
each part of an old script that holds no rule, with why; and prints `Dropped: <n> of <m>, in <the file>`, then each
other ruling's question as `Q<n>: <question>`, the settings' last. Then prints `FAILS: <n>`, unless a file can't be
read. Exits 0 at `FAILS: 0`, else 1.
"""

import argparse
import filecmp
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import yaml
from markdown_it import MarkdownIt

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # the plugin's root, where tools/ is

from tools import list_rules

RULES = {
    rule["id"]: rule
    for rule in json.loads((Path(__file__).resolve().parents[1] / "rules.json").read_text(encoding="utf-8"))
}
KEPT = ("teach", "check")
GOES_TO = (*KEPT, "drop")
OLD_RULE = "another old rule says otherwise"  # a reason to drop a row, as work-compare.md words it
UNREAD = ("S1 ", "W1 ", "T1 ", "T2 ")  # how a line starts for a file that isn't there or can't be read
QUESTION = re.compile(r".+ Pick: \S.*")  # as tools/call_skill.py reads a question; one line, `.` stops at its end
MARKDOWN = MarkdownIt("commonmark")
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---(?:\n|\Z)", re.DOTALL)
TOP = ("h1", "h2")  # the headings that shape a SKILL.md: its title and its sections
# a SKILL.md's headings, with a Think section and without: its title, then its sections
SHAPES = (["#", "## In", "## Out", "## Think", "## Act"], ["#", "## In", "## Out", "## Act"])
INPUTS = ["Input", "What it must hold"]  # the heads of the table under `## In`
STEP = re.compile(r"\d+\. ")
# the library every skill's check runs on, at its pinned version, as a check's header names it
LIBRARY = json.loads((Path(__file__).resolve().parents[1] / "library.json").read_text(encoding="utf-8"))["skill_check"]


def fail(rule: str, where: object) -> str:
    """Write a broken rule's line: its id, where it broke, what it says and its fix."""
    return f"{rule} {where}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}"


def report(fails: list[str], told: list[str] | None = None, count: int | None = None) -> int:
    """Print the broken rules' lines, or with none what there is to tell, then the count; gives the exit code.

    The count is the lines', unless another is given. There is none when a file can't be read, since that hides how
    much is broken: call_skill.py would take a 1 for progress, and the next count for a setback.
    """
    ends = [] if any(line.startswith(UNREAD) for line in fails) else [f"FAILS: {count or len(fails)}"]
    sys.stdout.write("".join(f"{line}\n" for line in [*(fails or told or []), *ends]))
    return int(bool(fails))


def load(path: Path) -> Any:  # ruff: ignore[any-type]: whatever JSON the file holds
    """Read a JSON file; None when it can't be read."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None


def lines_of(path: Path) -> set[str] | None:
    """Read a written file's lines that hold something, the space around each taken off; None when it can't be read."""
    try:
        return {line.strip() for line in path.read_text(encoding="utf-8").splitlines()} - {""}
    except OSError, ValueError:
        return None


def split(text: str) -> tuple[dict[str, Any], str]:
    """Split a SKILL.md into its frontmatter's fields, none when it isn't YAML, and what follows it."""
    front = FRONTMATTER.match(text)
    try:
        fields = yaml.safe_load(front[1]) if front else {}
    except yaml.YAMLError:
        fields = {}
    return fields if isinstance(fields, dict) else {}, text[front.end() :] if front else text


def sections(body: str) -> tuple[list[str], dict[str, list[str]]]:
    """Give a SKILL.md's title and section headings in order, the title as `#`, and the lines under each."""
    lines = body.splitlines()
    heads = [head for head in MARKDOWN.parse("\n".join(lines)) if head.type == "heading_open" and head.tag in TOP]
    marks = ["#" if head.tag == "h1" else lines[head.map[0]].strip() for head in heads]
    ends = [*(head.map[0] for head in heads[1:]), len(lines)]
    return (
        marks,
        {  # only the lines that hold something
            mark: [line.rstrip() for line in lines[head.map[1] : end] if line.strip()]
            for mark, head, end in zip(marks, heads, ends, strict=True)
        },
    )


def starts(out: Path, fields: dict[str, Any]) -> bool:
    """Tell whether a skill only starts a workflow: its `metadata` names the file it `starts`, there in its plugin."""
    metadata = fields.get("metadata")
    workflow = metadata.get("starts") if isinstance(metadata, dict) else None
    return bool(workflow) and (out.parents[1] / str(workflow)).is_file()


def misfit(
    out: Path, fields: dict[str, Any], act: list[str], settings: dict[str, Any], kept: set[str]
) -> dict[str, bool]:
    """Hold what lets a skill be started by name and verify itself: its inputs, model, effort, check and hook.

    A skill that only starts a workflow is held to none of it. A skill without its one check, beside any old one among
    the files it `kept`, isn't also told what is wrong with the check, its hook and its last step.
    """
    if starts(out, fields):
        return {}
    checks = [check for check in (out / "scripts").glob("check_*.py") if f"scripts/{check.name}" not in kept]
    check = checks[0] if len(checks) == 1 else None
    code = check.read_text(encoding="utf-8") if check else ""
    command = f'"${{CLAUDE_PLUGIN_ROOT}}"/skills/{out.name}/scripts/{check.name if check else ""} --hook'
    hooks = {"Stop": [{"hooks": [{"type": "command", "command": command, "once": True}]}]}
    last = "\n".join(act[max((number for number, line in enumerate(act) if STEP.match(line)), default=0) :])
    return {
        "W10": not isinstance(fields.get("arguments"), list)
        or any(fields.get(name) != settings.get(name) for name in ("model", "effort")),
        "W11": check is not None and not (fields.get("hooks") == hooks and os.access(check, os.X_OK)),
        "W12": check is None,
        "W14": check is not None and f"scripts/{check.name}" not in last,
        "W16": check is not None and not (f'"{LIBRARY}"' in code and "skill_check.main(__file__, broken)" in code),
    }


def misshapen(out: Path, settings: dict[str, Any], kept: set[str]) -> list[str]:
    """Hold a SKILL.md that can be read to the shape every skill has, a line per rule it breaks."""
    fields, body = split((out / "SKILL.md").read_text(encoding="utf-8"))
    if not fields:
        return [fail("W7", out / "SKILL.md")]  # every other rule on the frontmatter would break too
    marks, under = sections(body)
    think, act = under.get("## Think"), under.get("## Act", [])
    arguments = fields.get("arguments")
    names = [str(name) for name in arguments] if isinstance(arguments, list) else []
    table = [[cell.strip() for cell in line.strip("|").split("|")] for line in under.get("## In", []) if line[0] == "|"]
    filled = re.compile(rf"(?<!\\)\$(?:{'|'.join(['ARGUMENTS', r'\d+', *map(re.escape, names)])})\b")
    broken = {
        "W5": fields.get("name") != out.name,
        "W6": marks not in SHAPES,
        "W7": not fields.get("description"),
        "W8": think is not None and not (think and all(line.endswith("?") for line in think)),
        "W9": "## In" not in "".join(act[:1]),
        "W13": table[:1] != [INPUTS] or [row[0] for row in table[2:]] != [f"`{name}`" for name in names],
        "W15": filled.search(body) is not None,
    } | misfit(out, fields, act, settings, kept)
    return [fail(rule, out / "SKILL.md") for rule, is_broken in broken.items() if is_broken]


def unsorted(row: dict[str, Any], ruling: dict[str, Any]) -> str:
    """Find the sorting rule a row's ruling breaks: its id, or nothing when the ruling breaks none."""
    if ruling.get("goes_to") not in GOES_TO:
        return "S2"
    if row.get("reads") == "steps" and ruling["goes_to"] != "drop":
        return "S6"
    dropped = ruling["goes_to"] == "drop"
    if dropped and ruling.get("reason") == OLD_RULE and not row["source"].startswith("old:"):
        return "S9"
    needed = dropped and not row["text"].startswith("#")
    return "S3" if not asks(ruling, needed=needed) or (needed and not ruling.get("reason")) else ""


def paired(ruled: list[tuple[dict[str, str], dict[str, Any]]]) -> tuple[list[str], list[str]]:
    """Hold each ruling that says its row is the `same_as` another to that one, both in the rulings and in the skill.

    Gives a line per row that names none it can share with, then per row said in another place than the one it names.
    A row the skill says and one its check holds are never in one place.
    """
    rulings = {row["id"]: ruling for row, ruling in ruled if ruling.get("goes_to") in KEPT}
    loose, apart = [], []
    for row, ruling in ((row, rulings[row["id"]]) for row, _ in ruled if "same_as" in rulings.get(row["id"], {})):
        other = rulings.get(str(ruling["same_as"]), ruling)
        if "same_as" in other:
            loose.append(fail("S8", named(row)))
        elif ruling["goes_to"] == other["goes_to"] and place(ruling) != place(other):
            apart.append(fail("W19", named(row)))
    return loose, apart


def place(ruling: dict[str, Any]) -> set[tuple[str, str]]:
    """Give where the skill says a kept row: its file and the line there, or its rule when it is checked."""
    names = ("rule",) if ruling["goes_to"] == "check" else ("file", "line")
    return list_rules.places({name: ruling[name] for name in names if name in ruling})


def asks(ruling: dict[str, Any], *, needed: bool = False) -> bool:
    """Tell whether a ruling's question is one line that ends in a pick; with none, whether it needs none."""
    question = ruling.get("question")
    return (
        isinstance(question, str) and QUESTION.fullmatch(question) is not None if "question" in ruling else not needed
    )


def named(row: dict[str, str]) -> str:
    """Name a row in a line: its id and its text."""
    return f"{row['id']} {json.dumps(row['text'], ensure_ascii=False)}"


def is_same(old: Path, new: Path) -> bool:
    """Tell whether two files are there and hold the same."""
    return old.is_file() and new.is_file() and filecmp.cmp(old, new, shallow=False)


def unwritten(
    sources: Path, out: Path, ruled: list[tuple[dict[str, str], dict[str, Any]]], settings: dict[str, Any]
) -> list[str]:
    """Hold the written skill to the rulings, each paired with its row.

    Gives a line when SKILL.md can't be read; else a line per teach row whose file doesn't hold its line, per check
    row whose rule rules.json doesn't hold, per old file kept but not there as it was, per dropped row still written,
    per reference file SKILL.md doesn't name, and for SKILL.md's shape.
    """
    skill_md = lines_of(out / "SKILL.md")
    if skill_md is None:
        return [fail("W1", out / "SKILL.md")]
    rules = load(out / "rules.json")
    ids = {rule.get("id") for rule in rules if isinstance(rule, dict)} if isinstance(rules, list) else set()
    said = list_rules.still_said(out, {row["id"]: ruling for row, ruling in ruled})
    fails, references, kept = [], set(), set()
    for row, ruling in ruled:
        file, line, old = str(ruling.get("file", "SKILL.md")), ruling.get("line"), row["source"].removeprefix("old:")
        broken = {"W18": row["id"] in said}
        if ruling.get("goes_to") == "teach":
            references.add(file)
            broken["W2"] = not (isinstance(line, str) and line.strip() in (lines_of(out / file) or ()))
            if row["text"] == f"The file {old}":
                kept.add(old)
                broken["W17"] = not is_same(sources / "old" / old, out / old)
        elif ruling.get("goes_to") == "check":
            broken["W3"] = ruling.get("rule") not in ids
        fails += [fail(rule, named(row)) for rule, is_broken in broken.items() if is_broken]
    unnamed = [file for file in sorted(references - {"SKILL.md"}) if not any(file in line for line in skill_md)]
    return fails + [fail("W4", file) for file in unnamed] + misshapen(out, settings, kept)


def tell(sources: Path, ruled: list[tuple[dict[str, str], dict[str, Any]]], settings: dict[str, Any]) -> list[str]:
    """Write the dropped rows to dropped.md; gives the line that counts them, then the other rulings' questions.

    A dropped heading may have no reason and no question. Then come the kept rows that are said where another is, each
    with that one and the line or rule that says both once it is written, and last the old scripts' parts with no row.
    """
    path = sources / "dropped.md"
    dropped = [(row, ruling) for row, ruling in ruled if ruling["goes_to"] == "drop"]
    kept = [ruling for _, ruling in ruled if ruling["goes_to"] != "drop"]
    reasons: dict[str, list[str]] = {}
    for row, ruling in dropped:
        question = f": {ruling['question']}" if "question" in ruling else ""
        line = f"- {named(row)}, in {row['source']}{question}\n"
        reasons.setdefault(str(ruling.get("reason", "a heading")), []).append(line)
    names = {row["id"]: named(row) for row, _ in ruled}
    for row, ruling in ruled:
        if "same_as" in ruling and ruling["goes_to"] in KEPT:
            said = f": {ruling.get('rule') or ruling.get('line')}" if list_rules.places(ruling) else ""
            line = f"- {named(row)}, in {row['source']}, as {names[ruling['same_as']]}{said}\n"
            reasons.setdefault("kept, and said once with another row", []).append(line)
    for entry in load(sources / "old-rules.json") or []:
        if "none" in entry:
            line = f"- {entry['unit']}, line {entry['line']}: {entry['none']}\n"
            reasons.setdefault("part of an old script with no rule", []).append(line)
    listed = "".join(f"\n## {reason}\n\n{''.join(lines)}" for reason, lines in reasons.items())
    path.write_text(f"# Dropped\n{listed}", encoding="utf-8")
    asked = [ruling["question"] for ruling in [*kept, settings] if "question" in ruling]
    questions = [f"Q{number}: {question}" for number, question in enumerate(asked, 1)]
    return [f"Dropped: {len(dropped)} of {len(ruled)}, in {path}", *questions]


def check(sources: Path, out: Path | None) -> tuple[list[str], list[str]]:
    """Hold the rulings to the rows and, given the skill's folder, the written skill to the rulings.

    Gives a line per broken rule, or, with none broken, what the rulings have to tell.
    """
    rows, rulings = load(sources / "sentences.json"), load(sources / "rulings.json")
    for found, kind, name in ((rows, list, "sentences.json"), (rulings, dict, "rulings.json")):
        if not isinstance(found, kind):
            return [fail("S1", sources / name)], []
    ruled = [(row, ruling if isinstance(ruling := rulings.get(row["id"]), dict) else {}) for row in rows]
    fails = [fail(rule, named(row)) for row, ruling in ruled if (rule := unsorted(row, ruling))]
    settings = found if isinstance(found := rulings.get("settings"), dict) else {}
    if not (settings.get("model") and settings.get("effort") and asks(settings)):
        fails.append(fail("S7", sources / "rulings.json"))
    loose, apart = paired(ruled)
    fails += loose + (unwritten(sources, out, ruled, settings) + apart if out else [])
    return fails, [] if fails else tell(sources, ruled, settings)


def main(argv: list[str] | None = None) -> int:
    """Check the folders named on the command line and print the lines; 0 when no rule is broken, else 1."""
    parser = argparse.ArgumentParser(description="Check write-skill's rulings, and the skill written from them.")
    parser.add_argument("sources", type=Path, help="the folder holding sentences.json and rulings.json")
    parser.add_argument("--written", type=Path, metavar="OUT", help="the skill's folder, to check what was written too")
    args = parser.parse_args(argv)
    return report(*check(args.sources, args.written.resolve() if args.written else None))


if __name__ == "__main__":
    sys.exit(main())
