#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["jsonschema==4.26.0"]
# ///
"""Check write-skill's work: every rule ruled, then every ruling carried into the skill.

Usage:
    check_sort.py sort <sources folder> <skill folder>       after the sort: the S rules
    check_sort.py written <sources folder> <skill folder>    after the writing: the S rules again, then the W rules

The rules, their ids and their fixes are in rules.json, beside this script's folder. Prints
`FAIL <id>: <what is wrong>. Fix: <fix>` for each break, then `FAILS: <n>`, and exits 1 when n > 0. With no break,
prints a `Q<n>: <row id>: <question> Pick: <pick>` line for each row that carries a question.
"""

import json
import os
import re
import shlex
import sys
from pathlib import Path
from typing import Any

import jsonschema

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import list_rules  # ruff: ignore[module-import-not-at-top-of-file]: found through tools/, put on the path above

RULES = {
    rule["id"]: rule for rule in json.loads((Path(__file__).parents[1] / "rules.json").read_text(encoding="utf-8"))
}
SCHEMA = json.loads((ROOT / "tools" / "config" / "skill.schema.json").read_text(encoding="utf-8"))
CONFIG = list_rules.CONFIG
NAME = re.compile(r"^[a-z]+-[a-z]+$")
REPEATS = re.compile(CONFIG["repeats_pattern"])
TEACH_FILE = re.compile(r"^(SKILL|work-[a-z0-9-]+)\.md$")


class Report:
    """The breaks found so far."""

    def __init__(self) -> None:
        """Start with none."""
        self.lines: list[str] = []

    def fail(self, rule: str, what: str) -> None:
        """Add a break of a rule, with the rule's fix."""
        self.lines.append(f"FAIL {rule}: {what}. Fix: {RULES[rule]['fix']}")


def excused(row: dict[str, Any], by_id: dict[str, dict[str, Any]]) -> bool:
    """Tell whether a drop needs no question: it isn't a rule, or it repeats a row that is kept.

    Returns:
        Whether the drop is excused.

    """
    why = str(row.get("why", ""))
    if why.startswith(CONFIG["not_a_rule"]):
        return True
    match = REPEATS.match(why)
    return bool(match) and by_id.get(match[1], {}).get("goes_to") in {"teach", "check"}


def sorted_rows(sources: Path, report: Report) -> list[dict[str, Any]]:
    """Check the rulings: S1 to S6.

    Returns:
        The rows, or none when the file can't be read.

    """
    path = sources / CONFIG["rulings_file"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        rows, old = data["rows"], data.get("old", [])
    except (OSError, ValueError, KeyError, TypeError) as error:
        report.fail("S1", f"{path} can't be read as rows: {error}")
        return []
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in [*rows, *old]):
        report.fail("S1", f"{path}: rows isn't a list of rows")
        return []
    have = {(list_rules.file_of(str(row.get("source", ""))), row.get("text")) for row in rows}
    for row in [*list_rules.source_rows(sources), *old]:
        if (list_rules.file_of(str(row.get("source"))), row.get("text")) not in have:
            report.fail("S2", f"no row for {row.get('source')}: {str(row.get('text'))[:60]!r}")
    listed, old_prefix = CONFIG["listed_prefix"], CONFIG["old_prefix"]
    by_id = {str(row.get("id")): row for row in rows}
    for row in rows:
        rid = str(row.get("id", "?"))
        if row.get("goes_to") not in CONFIG["goes_to"]:
            report.fail("S3", f"{rid} goes to {row.get('goes_to')!r}")
        if not str(row.get("why", "")).strip():
            report.fail("S4", f"{rid} has no why")
        owners = rid.startswith(listed) and not str(row.get("source", "")).startswith(old_prefix)
        asked = " Pick: " in str(row.get("question", ""))
        if row.get("goes_to") == "drop" and owners and not asked and not excused(row, by_id):
            report.fail("S5", f"{rid} drops the owner's words with no question")
        if not rid.startswith(listed) and not (
            re.fullmatch(rf"{CONFIG['added_prefix']}\d+", rid) and row.get("source") and row.get("text")
        ):
            report.fail("S6", f"added row {rid} needs an id A<n>, a source and a text")
    return rows


def frontmatter(text: str) -> dict[str, str]:
    """Read a SKILL.md's frontmatter as `key: value` lines.

    Returns:
        Each key's value.

    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
    pairs = (line.partition(":") for line in lines[1:end])
    return {key.strip(): value.strip() for key, sep, value in pairs if sep}


def check_skill_md(skill: Path, report: Report) -> None:
    """Check SKILL.md: W1 and W2."""
    path = skill / "SKILL.md"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    meta = frontmatter(text)
    if meta.get("name") != skill.name or not NAME.match(skill.name):
        name = meta.get("name")
        report.fail("W1", f"SKILL.md's name is {name!r}, the folder is {skill.name!r}: both one action-object name")
    if not meta.get("description"):
        report.fail("W1", "SKILL.md has no description")
    if "call_skill.py" not in text:
        report.fail("W2", "SKILL.md doesn't run call_skill.py")


def named_files(workflow: dict[str, Any]) -> list[tuple[str, str]]:
    """List what skill.json names: each work file, each script in the skill's folder, each cmd that won't split.

    Returns:
        Each file's kind and its path in the skill's folder, once each, in order.

    """
    found = []
    for step in workflow.get("steps", []):
        entries = [(step["type"], step["cmd"]), *((e["action"], e["cmd"]) for e in step.get("status", []))]
        for kind, cmd in entries:
            if kind == "claude":
                found.append(("work file", cmd))
                continue
            try:
                words = shlex.split(cmd)
            except ValueError:
                found.append(("cmd that won't split into words", cmd))
                continue
            found += [("script", word.removeprefix("{skill}/")) for word in words[:1] if word.startswith("{skill}/")]
    return list(dict.fromkeys(found))


def check_skill_json(skill: Path, report: Report) -> set[str]:
    """Check skill.json: W3.

    Returns:
        The scripts it runs, by path in the skill's folder.

    """
    path = skill / "skill.json"
    try:
        text = path.read_text(encoding="utf-8")
        workflow = json.loads(text)
        jsonschema.validate(workflow, SCHEMA)
    except (OSError, ValueError) as error:
        report.fail("W3", f"{path}: {error}")
        return set()
    except jsonschema.ValidationError as error:
        report.fail("W3", f"{path}: {'/'.join(map(str, error.absolute_path)) or 'top level'}: {error.message}")
        return set()
    files = named_files(workflow)
    for kind, name in files:
        if kind.startswith("cmd"):
            report.fail("W3", f"skill.json has a {kind}: {name}")
        elif not (skill / name).is_file():
            report.fail("W3", f"skill.json names {kind} {name}, not in {skill}")
    for written in [path, *(skill / name for kind, name in files if kind == "work file")]:
        if written.is_file() and "{{" in written.read_text(encoding="utf-8"):
            report.fail("W3", f"{written.name} holds a placeholder in double braces")
    return {name for kind, name in files if kind == "script"}


def plain(line: str) -> str:
    """Give a line without its list marker and with its spaces collapsed, to compare lines as written.

    Returns:
        The plain line.

    """
    return " ".join(list_rules.LIST_MARKER.sub("", line).split())


def check_rows(skill: Path, rows: list[dict[str, Any]], report: Report) -> list[str]:
    """Check each teach and check row is carried into the skill: W4 and W5.

    Returns:
        The rule ids in the skill's rules.json.

    """
    for row in (r for r in rows if r.get("goes_to") == "teach"):
        name, line = str(row.get("file", "")), plain(str(row.get("line", "")))
        path = skill / name
        lines = {plain(each) for each in path.read_text("utf-8").splitlines()} if path.is_file() else set()
        if not (TEACH_FILE.match(name) and line and line in lines):
            report.fail("W4", f"{row.get('id')}: {name!r} has no line {line[:60]!r}")
    path = skill / "rules.json"
    try:
        rules = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
        ids = [str(rule["id"]) for rule in rules if rule.get("rule") and rule.get("fix")]
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        report.fail("W5", f"{path}: isn't a list of id, rule, fix: {error}")
        return []
    named = {str(row.get("line", "")).strip(): row.get("id") for row in rows if row.get("goes_to") == "check"}
    for line, rid in named.items():
        if line not in ids:
            report.fail("W5", f"{rid}: {line!r} isn't a rule id in rules.json")
    for rule_id in ids:
        if rule_id not in named:
            report.fail("W5", f"rules.json's {rule_id} comes from no check row")
    return ids


def names(rule_id: str, text: str) -> bool:
    """Tell whether a text names a rule id: C1 in `"C1"` or `test_broken_C1_`, never in C10 or XC1.

    Returns:
        Whether it does.

    """
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(rule_id)}(?![0-9])", text) is not None


def check_scripts(skill: Path, ids: list[str], run: set[str], report: Report) -> None:
    """Check the check scripts and their tests: W6, W7 and W8."""
    scripts = sorted((skill / "scripts").glob("check_*.py"))
    texts = {path: path.read_text(encoding="utf-8") for path in scripts}
    tests = {path: path.read_text(encoding="utf-8") for path in sorted((skill / "tests").glob("test_check_*.py"))}
    for rule_id in ids:
        holders = [path for path, text in texts.items() if names(rule_id, text)]
        if not holders:
            report.fail("W6", f"no check script names {rule_id}")
        elif not any(path.relative_to(skill).as_posix() in run for path in holders):
            report.fail("W6", f"skill.json runs no script that names {rule_id}")
        if not any(names(rule_id, text) for text in tests.values()):
            report.fail("W8", f"no test names {rule_id}")
    for path, text in texts.items():
        if not text.startswith("#!") or not os.access(path, os.X_OK):
            report.fail("W7", f"{path.relative_to(skill)} has no #! line or isn't executable")
        if skill / "tests" / f"test_{path.name}" not in tests:
            report.fail("W8", f"{path.relative_to(skill)} has no tests/test_{path.name}")


def main(argv: list[str] | None = None) -> int:
    """Run the checks the stage names and print the report.

    Returns:
        0 with no break, else 1.

    """
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 3 or args[0] not in {"sort", "written"}:  # ruff: ignore[magic-value-comparison]: the stage and two folders
        sys.stdout.write("usage: check_sort.py sort|written <sources folder> <skill folder>\n")
        return 1
    stage, sources, skill = args[0], Path(args[1]), Path(args[2])
    report = Report()
    rows = sorted_rows(sources, report)
    if stage == "written":
        check_skill_md(skill, report)
        run = check_skill_json(skill, report)
        ids = check_rows(skill, rows, report)
        check_scripts(skill, ids, run, report)
    sys.stdout.write("".join(f"{line}\n" for line in report.lines))
    sys.stdout.write(f"FAILS: {len(report.lines)}\n")
    if not report.lines:
        asked = [row for row in rows if " Pick: " in str(row.get("question", ""))]
        sys.stdout.write("".join(f"Q{n}: {row['id']}: {row['question']}\n" for n, row in enumerate(asked, 1)))
    return 1 if report.lines else 0


if __name__ == "__main__":
    sys.exit(main())
