#!/usr/bin/env -S uv run --no-project --python 3.14 python
# Copyright 2026 Bold Minds
"""Lint one skill folder: read its files and say what breaks the shape every skill shares. Runs nothing.

Usage (the first line runs it on the repo's pinned Python, through uv):
    lint_skill.py <skill folder>

Its rules and settings are in config/lint.json beside it. Prints `FAIL L<n>: <what>. Fix: <how>` for each break,
then `lint-skill: FAILS: <n>`; exits 1 when n > 0.
"""

import argparse
import ast
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

CONFIG = json.loads((Path(__file__).resolve().parent / "config" / "lint.json").read_text(encoding="utf-8"))
RULES: dict[str, str] = CONFIG["rules"]
SECTIONS = tuple(CONFIG["sections"])
MAX_DESCRIPTION: int = CONFIG["max_description"]
NAME = re.compile(CONFIG["name_pattern"])
SHOUTS = re.compile(r"\b(?:" + "|".join(map(re.escape, CONFIG["shouted_words"])) + r")\b")
FENCE = re.compile(r"^\s*(```|~~~).*?^\s*\1[^\n]*$", re.MULTILINE | re.DOTALL)
DONE = re.compile(r"Done: (none: \S.*|(?!none:)\S.*)")
NAMED_PATH = re.compile(
    r"(?:(?<=<this SKILL\.md's folder>/)|(?<![\w/.<>-]))"
    r"((?:" + "|".join(map(re.escape, CONFIG["named_folders"])) + r")/[\w.-]+(?:/[\w.-]+)*)(?![\w<*/-])"
)
UNNAMED = frozenset(CONFIG["unnamed_files"])
OPEN_1, SHUT_1 = "\N{LEFT SINGLE QUOTATION MARK}", "\N{RIGHT SINGLE QUOTATION MARK}"
OPEN_2, SHUT_2 = "\N{LEFT DOUBLE QUOTATION MARK}", "\N{RIGHT DOUBLE QUOTATION MARK}"


@dataclass
class Report:
    """The FAIL lines found so far."""

    fails: list[str] = field(default_factory=list)

    def fail(self, rule: str, what: str, fix: str) -> None:
        """Add a FAIL line for rule."""
        self.fails.append(f"FAIL {rule}: {what}. Fix: {fix}")


def frontmatter(text: str) -> dict[str, str]:
    """Read a SKILL.md's frontmatter fields, a folded or indented value joined onto one line.

    Returns:
        Each field's value by its name; empty when there is no frontmatter.

    """
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return {}
    fields: dict[str, str] = {}
    key = ""
    for line in match.group(1).splitlines():
        head = re.match(r"([a-z][\w-]*):\s*(.*)", line)
        if head:
            key = head.group(1)
            fields[key] = head.group(2).strip()
        elif key and line.startswith((" ", "\t")):
            fields[key] = f"{fields[key]} {line.strip()}".strip()
    return {k: re.sub(r"^[>|][-+]?\s*", "", v).strip().strip("\"'") for k, v in fields.items()}


def sections(text: str) -> list[tuple[str, str]]:
    """Split a SKILL.md by its `## ` headings; a fenced code block is a sample, so it is dropped first.

    Returns:
        Each section's heading and body, in the file's order, repeats included.

    """
    parts = re.split(r"^## (.+?)\s*$", FENCE.sub("", text), flags=re.MULTILINE)
    return [(parts[i], parts[i + 1]) for i in range(1, len(parts), 2)]


def section(text: str, name: str) -> str:
    """Read the first section with this heading.

    Returns:
        Its body, or an empty string.

    """
    return next((body for head, body in sections(text) if head == name), "")


def done_line(text: str) -> str | None:
    """Read the last line of `## Out`: `Done: <command>` or `Done: none: <why>`.

    Returns:
        The command, or `none: <why>`; None when the last line is neither.

    """
    lines = [line.strip() for line in section(text, "Out").splitlines() if line.strip()]
    if not lines:
        return None
    match = DONE.fullmatch(lines[-1].removeprefix("- ").strip("`").strip())
    return match.group(1) if match else None


def first_step(act: str) -> str:
    """Read Act's first numbered step, with its wrapped lines.

    Returns:
        The step's text, or an empty string.

    """
    match = re.search(r"^1\.\s(.*?)(?=^\s*\d+\.\s|\Z)", act, re.MULTILINE | re.DOTALL)
    return match.group(1) if match else ""


def unquoted(text: str) -> str:
    """Drop code blocks, backticked spans and quoted strings, where a shouted word is quoted, not shouted.

    Returns:
        The rest of the text.

    """
    text = FENCE.sub("", text)
    text = re.sub(r"`[^`\n]*`", "", text)
    text = re.sub(r"(?<!\w)'[^'\n]*'(?!\w)", "", text)  # single quotes, not an apostrophe inside a word
    return re.sub(rf'"[^"\n]*"|{OPEN_2}[^{SHUT_2}\n]*{SHUT_2}|{OPEN_1}[^{SHUT_1}\n]*{SHUT_1}', "", text)


def lint_frontmatter(skill: Path, text: str, report: Report) -> None:
    """L2: name, description and model."""
    fields = frontmatter(text)
    name = fields.get("name", "")
    if name != skill.name or not NAME.fullmatch(name):
        report.fail(
            "L2",
            f"name {name!r} isn't the folder's name {skill.name!r} in action-object form",
            "set `name:` to `<action>-<object>` and name the folder the same",
        )
    description = fields.get("description", "")
    if not description:
        report.fail("L2", "no description", "add `description:`, what the skill does and when to use it")
    elif len(description) > MAX_DESCRIPTION:
        report.fail(
            "L2",
            f"the description is {len(description)} characters, over {MAX_DESCRIPTION:,}",
            "cut it to what the skill does and when to use it",
        )
    if not fields.get("model"):
        report.fail("L2", "no model", "add `model:`, the model the skill runs on")


def lint_sections(text: str, report: Report) -> None:
    """L3 and L4: the four sections, each once and in order; Act's first step; and the Done line."""
    heads = [head for head, _ in sections(text) if head in SECTIONS]
    if heads != list(SECTIONS):
        report.fail(
            "L3",
            f"the sections are {', '.join(heads) or 'none'}",
            f"use {', '.join(f'`## {name}`' for name in SECTIONS)}, each once, in that order",
        )
    step = first_step(section(text, "Act"))
    if "## In" not in step and "--inputs" not in step:
        report.fail(
            "L4",
            "Act's first step doesn't check the inputs",
            "make step 1 run the check with `--inputs`, or check each input against `## In`, and say what is missing",
        )
    if done_line(text) is None:
        report.fail(
            "L4",
            "the last line of `## Out` isn't `Done: <command>` or `Done: none: <why>`",
            "end `## Out` with the command that checks the output, or `Done: none:` and why no rule is decidable",
        )


def lint_shouts(text: str, report: Report) -> None:
    """L5: shouted words."""
    for word in sorted(set(SHOUTS.findall(unquoted(text)))):
        report.fail("L5", f"{word} is shouted", "say it in plain case, or quote it in backticks")


def parse(text: str) -> ast.Module | None:
    """Parse a script.

    Returns:
        Its syntax tree, or None when it doesn't parse.

    """
    try:
        return ast.parse(text)
    except SyntaxError:
        return None


def prints_fails(tree: ast.Module | None) -> bool:
    """Whether a script holds `FAILS:` in a string it can print, not only in a comment.

    Returns:
        True when a string constant, or part of an f-string, holds it.

    """
    return tree is not None and any(
        isinstance(node, ast.Constant) and isinstance(node.value, str) and "FAILS:" in node.value
        for node in ast.walk(tree)
    )


def rule_ids(skill: Path) -> list[str]:
    """Read the rule ids in the skill's rules.json: an object of `"<id>": {"rule": …, "fix": …}`.

    Returns:
        The ids, or none when the file is missing, isn't JSON, or isn't an object.

    """
    path = skill / "rules.json"
    try:
        rules = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError, json.JSONDecodeError:
        return []
    return [str(rule) for rule in rules] if isinstance(rules, dict) else []


def lint_check(skill: Path, script: Path, ids: list[str], report: Report) -> None:
    """L6 and L7 for one check script and its tests file."""
    text = script.read_text(encoding="utf-8-sig")
    rel = script.relative_to(skill).as_posix()
    if not text.startswith("#!") or not os.access(script, os.X_OK):
        report.fail("L6", f"{rel} has no shebang or isn't executable", "start it with the repo's uv shebang; chmod +x")
    if not prints_fails(parse(text)):
        report.fail("L6", f"{rel} doesn't print `FAILS:`", "print `FAILS: <n>` last and exit 1 when n > 0")
    test = skill / "tests" / f"test_{script.stem}.py"
    if not test.is_file():
        report.fail("L6", f"{rel} has no tests/{test.name}", "add a good output that passes, and a broken one per rule")
        return
    tests = test.read_text(encoding="utf-8-sig")
    if not re.search(r"def test_good_\w+", tests):
        report.fail("L7", f"tests/{test.name} has no `test_good_<what>`", "add one good output that passes")
    for rule in ids:
        if not re.search(rf"[\"']{re.escape(rule)}[\"']", tests):
            report.fail(
                "L7",
                f"rules.json's {rule} isn't named in tests/{test.name}",
                f'add a broken output for it, a table row run in `self.subTest(rule="{rule}")`',
            )


def lint_paths(skill: Path, text: str, report: Report) -> None:
    """L8: every path SKILL.md names outside a code sample exists, and every file in the folder is named."""
    for rel in sorted({match.group(1).rstrip(".") for match in NAMED_PATH.finditer(FENCE.sub("", text))}):
        if not (skill / rel).exists():
            report.fail("L8", f"SKILL.md names {rel}, which isn't in the folder", "write it, or drop the name")
    for path in sorted(skill.rglob("*")):
        rel = path.relative_to(skill)
        hidden = rel.parts[0] == "tests" or "__pycache__" in rel.parts or any(p.startswith(".") for p in rel.parts)
        if path.is_file() and not hidden and rel.name not in UNNAMED and rel.as_posix() not in text:
            report.fail(
                "L8", f"{rel.as_posix()} isn't named in SKILL.md", "name it where the skill uses it, or delete it"
            )


def lint_cases(skill: Path, report: Report) -> None:
    """L9: the sample cases, when there is a tests/cases/ folder."""
    cases = skill / "tests" / "cases"
    if not cases.is_dir():
        return
    folders = sorted(p for p in cases.iterdir() if p.is_dir() and not p.name.startswith("."))
    if not folders:
        report.fail("L9", "tests/cases/ holds no case", "add a case folder with prompt.md and its inputs, or remove it")
    for case in folders:
        if not (case / "prompt.md").is_file():
            report.fail(
                "L9",
                f"tests/cases/{case.name} has no prompt.md",
                "write the request a caller would make, naming its inputs",
            )


def lint(skill: Path) -> list[str]:
    """Lint one skill folder.

    Returns:
        The FAIL lines, then the FAILS line.

    """
    report = Report()
    skill_md = skill / "SKILL.md"
    if not skill_md.is_file():
        report.fail("L1", f"no SKILL.md in {skill}", "write SKILL.md, or point at the skill's folder")
    else:
        text = skill_md.read_text(encoding="utf-8-sig")
        lint_frontmatter(skill, text, report)
        lint_sections(text, report)
        lint_shouts(text, report)
        checks = sorted((skill / "scripts").glob("check_*.py"))
        ids = rule_ids(skill)
        if checks and not ids:
            report.fail(
                "L6",
                "the skill has check scripts and no rules in rules.json",
                'write rules.json: {"C1": {"rule": "<rule, one line>", "fix": "<how>"}}',
            )
        for script in checks:
            lint_check(skill, script, ids, report)
        lint_paths(skill, text, report)
        lint_cases(skill, report)
    return [*report.fails, f"lint-skill: FAILS: {len(report.fails)}"]


def main(argv: list[str] | None = None) -> int:
    """Lint the skill folder named on the command line and print the lines.

    Returns:
        0 when nothing fails, else 1.

    """
    parser = argparse.ArgumentParser(description="Lint one skill folder. Reads its files; runs nothing.")
    parser.add_argument("skill", type=Path, help="the skill's folder, holding SKILL.md")
    lines = lint(parser.parse_args(argv).skill.resolve())
    sys.stdout.write("".join(f"{line}\n" for line in lines))
    return 0 if lines == ["lint-skill: FAILS: 0"] else 1


if __name__ == "__main__":
    sys.exit(main())
