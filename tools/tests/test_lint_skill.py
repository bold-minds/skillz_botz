# Copyright 2026 Bold Minds
"""lint_skill.py: a good skill lints clean; each broken skill fails with its rule's id only."""

import contextlib
import importlib.util
import io
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import ModuleType

HERE = Path(__file__).resolve().parents[1]

SKILL_MD = """---
name: sum-notes
description: Sum the numbers in a notes file. Use when notes need a total.
model: sonnet
---

# Sum notes

## In
- The notes: a file with a number on each line.

## Out
- `result.md`: the total.

Done: <this SKILL.md's folder>/scripts/check_result.py <output folder>

## Think
- Is every line a number?

## Act
1. Check the notes against `## In`, with `scripts/check_result.py --inputs`.
2. Write the total.
"""

CHECK = """#!/usr/bin/env python3
print("FAILS: 0")
"""

RULES_JSON = '{"C1": {"rule": "result.md exists", "fix": "write the total"}}\n'

TEST = """import unittest


class TestCheckResult(unittest.TestCase):
    def test_good_output_passes(self):
        pass

    def test_broken_outputs_fail_their_rule(self):
        for rule in ["C1"]:
            with self.subTest(rule=rule):
                pass
"""

DESCRIPTION = "Sum the numbers in a notes file. Use when notes need a total."
STEP_1 = "1. Check the notes against `## In`, with `scripts/check_result.py --inputs`."
THINK = "## Think\n- Is every line a number?\n\n"
ACT = f"## Act\n{STEP_1}\n2. Write the total.\n"
MD = "SKILL.md"
SCRIPT = "scripts/check_result.py"
TESTS = "tests/test_check_result.py"
RULES = "rules.json"
BOM = "\N{ZERO WIDTH NO-BREAK SPACE}"
DONE = "Done: <this SKILL.md's folder>/scripts/check_result.py <output folder>"


def load() -> ModuleType:
    """Import lint_skill.py by its path.

    Returns:
        The module.

    Raises:
        ImportError: when the script can't be found.

    """
    spec = importlib.util.spec_from_file_location("lint_skill", HERE / "lint_skill.py")
    if spec is None or spec.loader is None:
        raise ImportError(HERE)
    module = importlib.util.module_from_spec(spec)
    sys.modules["lint_skill"] = module
    spec.loader.exec_module(module)
    return module


lint_skill = load()


def write(path: Path, text: str) -> None:
    """Write a file, making its folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(root: Path) -> Path:
    """Build the good skill, sum-notes, in root.

    Returns:
        The skill's folder.

    """
    skill = root / "sum-notes"
    write(skill / MD, SKILL_MD)
    write(skill / SCRIPT, CHECK)
    (skill / SCRIPT).chmod(0o755)
    write(skill / RULES, RULES_JSON)
    write(skill / TESTS, TEST)
    write(skill / "tests" / "cases" / "basic" / "prompt.md", "Sum the notes in notes.md.\n")
    write(skill / "tests" / "cases" / "basic" / "notes.md", "1\n2\n")
    return skill


def change(rel: str, old: str, new: str) -> Callable[[Path], Path | None]:
    """Change one file of the good skill.

    Returns:
        A function that makes the change in a skill folder.

    """

    def apply(skill: Path) -> None:
        text = (skill / rel).read_text(encoding="utf-8")
        if text.count(old) != 1:
            raise ValueError(old)
        (skill / rel).write_text(text.replace(old, new), encoding="utf-8")

    return apply


def rename(name: str) -> Callable[[Path], Path | None]:
    """Give the skill another name, in its frontmatter and its folder.

    Returns:
        A function that renames a skill folder and returns its new path.

    """

    def apply(skill: Path) -> Path:
        change(MD, "name: sum-notes", f"name: {name}")(skill)
        return skill.rename(skill.with_name(name))

    return apply


def fail_ids(lines: list[str]) -> set[str]:
    """Read the rule ids of the FAIL lines.

    Returns:
        The ids.

    """
    return {match.group(1) for line in lines if (match := re.match(r"FAIL (\w+): ", line))}


BROKEN: list[tuple[str, str, Callable[[Path], Path | None]]] = [
    ("no SKILL.md", "L1", lambda skill: (skill / MD).unlink()),
    ("name isn't the folder's", "L2", change(MD, "name: sum-notes", "name: add-notes")),
    ("name isn't action-object", "L2", rename("sumnotes")),
    ("no description", "L2", change(MD, "description: Sum", "about: Sum")),
    ("description of 1,025 characters", "L2", change(MD, DESCRIPTION, "x" * 1_025)),
    ("no model", "L2", change(MD, "model: sonnet\n", "")),
    ("a section missing", "L3", change(MD, "## Think\n- Is every line a number?\n\n", "")),
    ("sections out of order", "L3", change(MD, THINK + ACT, ACT + "\n" + THINK.rstrip("\n") + "\n")),
    ("a section twice", "L3", change(MD, "2. Write the total.\n", "2. Write the total.\n\n## In\n- More notes.\n")),
    ("first step checks nothing", "L4", change(MD, STEP_1, "1. Read the notes.")),
    (
        "only step 2 checks the inputs",
        "L4",
        change(MD, STEP_1 + "\n2. Write the total.", "1. Write the total.\n2. Check the notes against `## In`."),
    ),
    ("no Done line", "L4", change(MD, DONE, "Run the check.")),
    ("Done line only in a sample", "L4", change(MD, DONE, f"```\n{DONE}\n```")),
    ("Done: none with no why", "L4", change(MD, DONE, "Done: none:")),
    ("a shouted word", "L5", change(MD, "Is every line", "IMPORTANT: is every line")),
    ("check has no shebang", "L6", change(SCRIPT, "#!/usr/bin/env python3\n", "")),
    ("check isn't executable", "L6", lambda skill: (skill / SCRIPT).chmod(0o644)),
    ("no rules.json", "L6", lambda skill: (skill / RULES).unlink()),
    ("an empty rules.json", "L6", lambda skill: write(skill / RULES, "{}\n")),
    ("rules.json that isn't JSON", "L6", lambda skill: write(skill / RULES, "C1: result.md exists\n")),
    ("rules.json that isn't an object", "L6", lambda skill: write(skill / RULES, '["C1"]\n')),
    ("check prints no FAILS", "L6", change(SCRIPT, 'print("FAILS: 0")', 'print("done")')),
    ("FAILS only in a comment", "L6", change(SCRIPT, 'print("FAILS: 0")', 'print("done")  # FAILS: 0')),
    ("check has no tests file", "L6", lambda skill: (skill / TESTS).unlink()),
    ("tests have no good output", "L7", change(TESTS, "def test_good_output_passes", "def test_output_passes")),
    ("a rule the tests never name", "L7", change(RULES, '"write the total"}}', '"write the total"}, "C2": {}}')),
    ("SKILL.md names a missing file", "L8", change(MD, "2. Write the total.", "2. Read `references/style.md`.")),
    (
        "a missing file under this skill's folder",
        "L8",
        change(MD, "2. Write the total.", "2. Read <this SKILL.md's folder>/references/missing.md."),
    ),
    ("a file SKILL.md doesn't name", "L8", lambda skill: write(skill / "scripts" / "extra.py", "")),
    ("an empty cases folder", "L9", lambda skill: shutil.rmtree(skill / "tests" / "cases" / "basic")),
    ("a case with no prompt", "L9", lambda skill: write(skill / "tests" / "cases" / "two" / "notes.md", "3\n")),
]

STILL_GOOD: list[tuple[str, Callable[[Path], Path | None]]] = [
    (
        "a sample with headings in Out",
        change(MD, "- `result.md`: the total.\n", "- `result.md`:\n\n```\n## Total\n3\n```\n"),
    ),
    (
        "shouts in backticks, quotes and code",
        change(MD, "Is every line", 'Is `NEVER` or "ALWAYS"\n```\nMUST\n```\nevery line'),
    ),
    ("a hidden cache folder", lambda skill: write(skill / ".ruff_cache" / "x" / "data", "")),
    ("a three-word name", rename("sum-all-notes")),
    ("Done: none with a why", change(MD, DONE, "Done: none: a total is read by eye")),
    ("no cases folder", lambda skill: shutil.rmtree(skill / "tests" / "cases")),
    ("step 1 runs --inputs", change(MD, STEP_1, "1. Run `scripts/check_result.py --inputs`; stop on a Missing line.")),
    (
        "a folded description",
        change(MD, f"description: {DESCRIPTION}", "description: >\n  Sum the numbers.\n  Use it."),
    ),
    ("a description of 1,024 characters", change(MD, DESCRIPTION, "x" * 1_024)),
    ("rules.json with a byte-order mark", lambda skill: write(skill / RULES, BOM + RULES_JSON)),
    ("FAILS in an f-string", change(SCRIPT, 'print("FAILS: 0")', 'n = 0\nprint(f"FAILS: {n}")')),
    ("a Done line in a backticked bullet", change(MD, DONE, f"- `{DONE}`")),
    ("a hidden case folder", lambda skill: write(skill / "tests" / "cases" / ".hidden" / "notes.md", "")),
    (
        "curly and single quotes",
        change(
            MD,
            "Is every line",
            "Is \N{LEFT SINGLE QUOTATION MARK}NEVER\N{RIGHT SINGLE QUOTATION MARK} or "
            "\N{LEFT DOUBLE QUOTATION MARK}ALWAYS\N{RIGHT DOUBLE QUOTATION MARK} or 'MUST' every line",
        ),
    ),
    ("a word holding a shout", change(MD, "Is every line", "Are the NOTES lines")),
    (
        "a path at a sentence's end",
        change(MD, "2. Write the total.", "2. Write the total; run scripts/check_result.py."),
    ),
    (
        "another placeholder's path",
        change(MD, "2. Write the total.", "2. Write the total; `<repo>/scripts/x.sh` ships."),
    ),
    (
        "a sample naming a file",
        change(MD, "- `result.md`: the total.\n", "- `result.md`:\n\n```\nreferences/x.md\n```\n"),
    ),
    (
        "a ~~~ sample with a heading",
        change(MD, "- `result.md`: the total.\n", "- `result.md`:\n\n~~~\n## Total\n~~~\n"),
    ),
    ("a byte-order mark", lambda skill: write(skill / MD, BOM + SKILL_MD)),
]


def lint_variant(changes: Callable[[Path], Path | None]) -> list[str]:
    """Build the good skill in a fresh folder, change it, and lint it.

    Returns:
        The printed lines.

    """
    with tempfile.TemporaryDirectory() as tmp:
        skill = build(Path(tmp))
        skill = changes(skill) or skill
        return lint_skill.lint(skill)


class TestGoodSkill(unittest.TestCase):
    """The happy path: good skills lint clean."""

    def test_good_skill_passes(self) -> None:
        """The good skill prints only the FAILS line, at 0."""
        self.assertEqual(lint_variant(lambda _: None), ["lint-skill: FAILS: 0"])

    def test_good_variants_still_pass(self) -> None:
        """Samples, quoted shouts, a hidden cache, a longer name and a Done with no check all lint clean."""
        for name, changes in STILL_GOOD:
            with self.subTest(name):
                self.assertEqual(lint_variant(changes), ["lint-skill: FAILS: 0"])

    def test_main_exits_0_when_clean(self) -> None:
        """Run from the command line on a good skill, it prints the FAILS line and exits 0."""
        with tempfile.TemporaryDirectory() as tmp:
            skill = build(Path(tmp))
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = lint_skill.main([str(skill)])
        self.assertEqual((code, stdout.getvalue()), (0, "lint-skill: FAILS: 0\n"))


class TestBrokenSkill(unittest.TestCase):
    """Each broken skill fails with its rule's id only."""

    def test_each_break_fails_with_its_rule_only(self) -> None:
        """Every variant fails with its own rule's id, and the count matches its FAIL lines."""
        for name, rule, breaks in BROKEN:
            with self.subTest(name, rule=rule):
                lines = lint_variant(breaks)
                self.assertEqual(fail_ids(lines), {rule}, lines)
                self.assertEqual(lines[-1], f"lint-skill: FAILS: {len(lines) - 1}")

    def test_fail_lines_say_the_fix(self) -> None:
        """A FAIL line says what is wrong and how to fix it."""
        lines = lint_variant(change(MD, "Is every line", "IMPORTANT: is every line"))
        self.assertEqual(lines[0], "FAIL L5: IMPORTANT is shouted. Fix: say it in plain case, or quote it in backticks")

    def test_main_exits_1_on_a_break(self) -> None:
        """Run from the command line on a broken skill, it exits 1."""
        with tempfile.TemporaryDirectory() as tmp:
            skill = build(Path(tmp))
            (skill / MD).unlink()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(lint_skill.main([str(skill)]), 1)


if __name__ == "__main__":
    unittest.main()
