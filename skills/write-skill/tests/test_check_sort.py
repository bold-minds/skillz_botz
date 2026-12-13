# Copyright 2026 Bold Minds
"""check_sort.py: a good sort and skill pass; each rule fails a broken one with its own id, and only that id."""

import contextlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import ModuleType

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load() -> ModuleType:
    """Import check_sort.py by its path.

    Returns:
        The module.

    Raises:
        ImportError: when the script can't be found.

    """
    spec = importlib.util.spec_from_file_location("check_sort", SCRIPTS / "check_sort.py")
    if spec is None or spec.loader is None:
        raise ImportError(SCRIPTS)
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_sort"] = module
    spec.loader.exec_module(module)
    return module


check_sort = load()

SKILL_MD = """---
name: sum-notes
description: Sum the numbers in a notes file. Use when a total is wanted.
---

# Sum notes

1. Run `<this skill's folder>/../../tools/call_skill.py <this skill's folder> notes=<file>`.
2. Reply with the lines it prints, as printed.
"""

WORK = """# Sum the notes

1. Add every number in `{notes}`.
2. Explain the sum in one line.
"""

CHECK = """#!/usr/bin/env -S uv run --no-project --python 3.14 python
# C1: the total is right
"""

TEST = """# test_broken_C1_wrong_total
"""

SKILL_JSON = {
    "inputs": [{"name": "notes", "must": "a file with a number on each line"}],
    "steps": [
        {"type": "claude", "cmd": "work-sum.md"},
        {
            "type": "script",
            "cmd": "{skill}/scripts/check_sum.py {notes}",
            "status": [{"type": "fail", "action": "claude", "cmd": "work-sum.md", "retry": 2}],
        },
    ],
}

RULINGS = {
    "R1": {"goes_to": "teach", "why": "the job", "file": "work-sum.md", "line": "Add every number in `{notes}`."},
    "R2": {"goes_to": "check", "why": "a script can add", "file": "rules.json", "line": "C1"},
    "R3": {"goes_to": "teach", "why": "judgment", "file": "work-sum.md", "line": "Explain the sum in one line."},
    "R4": {"goes_to": "drop", "why": "not a rule: a story"},
}

QUESTION = {"why": "a story the owner told", "question": "Drop the story? Pick: drop"}
OLD = [{"source": "old:SKILL.md:3", "text": "Read it."}]
NAMED = "the folder is 'sum-notes': both one action-object name"


class Fixture:
    """One row's copy of a good sort and the skill written from it."""

    def __init__(self, root: Path) -> None:
        """Point at the copy."""
        self.sources = root / "sources"
        self.skill = root / "sum-notes"
        self.rulings = self.sources / "rulings.json"

    def edit(self, **fields: object) -> None:
        """Set top-level fields of the rulings file."""
        data = json.loads(self.rulings.read_text(encoding="utf-8"))
        self.rulings.write_text(json.dumps(data | fields), encoding="utf-8")

    def edit_rows(self, change: Callable[[list[dict[str, Any]]], list[dict[str, Any]]]) -> None:
        """Rewrite the rows through a change."""
        rows = json.loads(self.rulings.read_text(encoding="utf-8"))["rows"]
        self.edit(rows=change(rows))

    def edit_row(self, row_id: str, **fields: str) -> None:
        """Set fields of one row."""
        self.edit_rows(lambda rows: [row | fields if row["id"] == row_id else row for row in rows])

    def write(self, name: str, text: str, mode: int = 0o644) -> None:
        """Write a file of the skill."""
        path = self.skill / name
        path.write_text(text, encoding="utf-8")
        path.chmod(mode)

    def flow(self, change: Callable[[dict[str, Any]], None]) -> None:
        """Rewrite skill.json through a change."""
        flow = json.loads(json.dumps(SKILL_JSON))
        change(flow)
        self.write("skill.json", json.dumps(flow))


@dataclass
class Case:
    """A row: how the good fixture is broken, the stage run, and the lines printed."""

    name: str
    lines: list[str]
    arrange: Callable[[Fixture], object] = lambda _: None
    stage: str = "written"
    args: list[str] = field(default_factory=list)


def fails(*found: tuple[str, str]) -> list[str]:
    """Give the lines a stage prints for these breaks: each with its rule's fix, then the count.

    Returns:
        The lines.

    """
    return [
        *(f"FAIL {rule}: {what}. Fix: {check_sort.RULES[rule]['fix']}" for rule, what in found),
        f"FAILS: {len(found)}",
    ]


class CheckSortTest(unittest.TestCase):
    """A good sort and skill, built once and copied for each row."""

    @classmethod
    def setUpClass(cls) -> None:
        """Build the sources, list and rule their rows, and write the skill."""
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name) / "base"
        fx = Fixture(cls.base)
        fx.sources.mkdir(parents=True)
        (fx.sources / "job.md").write_text("Add every number.\n", encoding="utf-8")
        (fx.sources / "words.md").write_text("The total must be right. Explain the sum. I wrote this late.\n", "utf-8")
        (fx.skill / "scripts").mkdir(parents=True)
        (fx.skill / "tests").mkdir()
        with contextlib.redirect_stdout(io.StringIO()):
            check_sort.list_rules.main([str(fx.sources), str(fx.skill)])
        fx.edit_rows(lambda rows: [row | RULINGS[row["id"]] for row in rows])
        fx.write("SKILL.md", SKILL_MD)
        fx.write("work-sum.md", WORK)
        fx.write("skill.json", json.dumps(SKILL_JSON))
        fx.write("rules.json", json.dumps([{"id": "C1", "rule": "the total is right", "fix": "add again"}]))
        fx.write("scripts/check_sum.py", CHECK, 0o755)
        fx.write("tests/test_check_sum.py", TEST)

    @classmethod
    def tearDownClass(cls) -> None:
        """Remove the temporary folder."""
        cls.tmp.cleanup()

    def act_rows(self, cases: list[Case]) -> list[tuple[Fixture, list[str], int]]:
        """Copy the good fixture for each row, break it as the row says, and run check_sort.py's main on it.

        Returns:
            Each row's fixture, the lines main printed and its exit code.

        """
        results = []
        for number, case in enumerate(cases):
            fx = Fixture(Path(shutil.copytree(self.base, Path(self.tmp.name) / f"{self._testMethodName}-{number}")))
            case.arrange(fx)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = check_sort.main(case.args or [case.stage, str(fx.sources), str(fx.skill)])
            results.append((fx, out.getvalue().splitlines(), code))
        return results

    def assert_rows(self, cases: list[Case], results: list[tuple[Fixture, list[str], int]], code: int) -> None:
        """Assert each row printed its lines, paths put in, and exited with the code."""
        for case, (fx, lines, got) in zip(cases, results, strict=True):
            with self.subTest(case.name):
                paths = {"<sources>": str(fx.sources), "<skill>": str(fx.skill)}
                expected = [self.sub(line, paths) for line in case.lines]
                self.assertEqual((lines, got), (expected, code))

    @staticmethod
    def sub(text: str, paths: dict[str, str]) -> str:
        """Put a row's paths in a text's tokens.

        Returns:
            The text.

        """
        for token, path in paths.items():
            text = text.replace(token, path)
        return text


class TestMain(CheckSortTest):
    """main(): check a stage of write-skill's work."""

    def test_main_succeeds(self) -> None:
        """A good sort and skill pass, and every question is printed."""
        # Arrange
        cases = [
            Case("a good sort", ["FAILS: 0"], stage="sort"),
            Case("a good skill", ["FAILS: 0"]),
            Case(
                "a sort with a question prints it",
                ["FAILS: 0", "Q1: R4: Drop the story? Pick: drop"],
                lambda fx: fx.edit_row("R4", **QUESTION),
                stage="sort",
            ),
            Case(
                "a skill with a question prints it",
                ["FAILS: 0", "Q1: R4: Drop the story? Pick: drop"],
                lambda fx: fx.edit_row("R4", **QUESTION),
            ),
            Case(
                "a drop that repeats a taught row asks nothing",
                ["FAILS: 0"],
                lambda fx: fx.edit_row("R4", why="repeats R3: the same"),
            ),
            Case(
                "an old sentence with its row",
                ["FAILS: 0"],
                lambda fx: (
                    fx.edit_rows(
                        lambda rows: [*rows, {**OLD[0], "id": "R5", "goes_to": "drop", "why": "not a rule: x"}]
                    ),
                    fx.edit(old=OLD),
                ),
            ),
        ]

        # Act
        results = self.act_rows(cases)

        # Assert
        self.assert_rows(cases, results, 0)

    def test_main_fails(self) -> None:
        """Each rule fails a broken sort or skill with its own id, and only that id."""
        # Arrange
        no_file = "[Errno 2] No such file or directory: '<sources>/rulings.json'"
        added = {"source": "job", "text": "a rule", "goes_to": "teach", "why": "w"}
        cases = [
            Case(
                "S1 no rulings file",
                fails(("S1", f"<sources>/rulings.json can't be read as rows: {no_file}")),
                lambda fx: fx.rulings.unlink(),
                stage="sort",
            ),
            Case(
                "S2 a row of the owner's words and one of the old skill gone",
                fails(
                    ("S2", "no row for words.md:1: 'The total must be right.'"),
                    ("S2", "no row for old:SKILL.md:3: 'Read it.'"),
                ),
                lambda fx: (fx.edit_rows(lambda rows: [r for r in rows if r["id"] != "R2"]), fx.edit(old=OLD)),
                stage="sort",
            ),
            Case(
                "S1 rows that aren't rows",
                fails(("S1", "<sources>/rulings.json: rows isn't a list of rows")),
                lambda fx: fx.edit(rows=["R1"]),
                stage="sort",
            ),
            Case("S3 a row unruled", fails(("S3", "R1 goes to ''")), lambda fx: fx.edit_row("R1", goes_to="")),
            Case("S4 a row with no why", fails(("S4", "R1 has no why")), lambda fx: fx.edit_row("R1", why=" ")),
            Case(
                "S5 a drop said to repeat a row that isn't kept",
                fails(("S5", "R4 drops the owner's words with no question")),
                lambda fx: fx.edit_row("R4", why="repeats R99: the same"),
                stage="sort",
            ),
            Case(
                "S6 an added row with no A id",
                fails(("S6", "added row X1 needs an id A<n>, a source and a text")),
                lambda fx: fx.edit_rows(lambda rows: [*rows, {"id": "X1", **added}]),
                stage="sort",
            ),
            Case(
                "W1 no frontmatter",
                fails(("W1", f"SKILL.md's name is None, {NAMED}"), ("W1", "SKILL.md has no description")),
                lambda fx: fx.write("SKILL.md", "# Sum notes\n\nRun call_skill.py.\n"),
            ),
            Case(
                "W2 SKILL.md runs no runner",
                fails(("W2", "SKILL.md doesn't run call_skill.py")),
                lambda fx: fx.write(
                    "SKILL.md", SKILL_MD.replace("`<this skill's folder>/../../tools/call_skill.py", "`run.py")
                ),
            ),
            Case(
                "W3 a placeholder left in double braces",
                fails(("W3", "work-sum.md holds a placeholder in double braces")),
                lambda fx: fx.write("work-sum.md", WORK + "3. Read {{notes}} again.\n"),
            ),
            Case(
                "W3 a skill.json the schema refuses",
                fails(
                    ("W3", "<skill>/skill.json: steps/0/cmd: 'work-sum.txt' does not match '\\\\.md$'"),
                    ("W6", "skill.json runs no script that names C1"),
                ),
                lambda fx: fx.flow(lambda flow: flow.update(steps=[{"type": "claude", "cmd": "work-sum.txt"}])),
            ),
            Case(
                "W3 a skill.json that isn't JSON",
                fails(
                    ("W3", "<skill>/skill.json: Expecting value: line 1 column 1 (char 0)"),
                    ("W6", "skill.json runs no script that names C1"),
                ),
                lambda fx: fx.write("skill.json", "nope"),
            ),
            Case(
                "W3 a cmd that won't split, and a work file not there",
                fails(
                    ("W3", "skill.json names work file work-sum.md, not in <skill>"),
                    ("W3", "skill.json has a cmd that won't split into words: {skill}/scripts/check_sum.py '{notes}"),
                    ("W4", "R1: 'work-sum.md' has no line 'Add every number in `{notes}`.'"),
                    ("W4", "R3: 'work-sum.md' has no line 'Explain the sum in one line.'"),
                    ("W6", "skill.json runs no script that names C1"),
                ),
                lambda fx: (
                    fx.flow(lambda flow: flow["steps"][1].update(cmd="{skill}/scripts/check_sum.py '{notes}")),
                    (fx.skill / "work-sum.md").unlink(),
                ),
            ),
            Case(
                "W4 a teach row pointing outside the skill",
                fails(("W4", "R3: '../sources/rulings.json' has no line 'Explain the sum in one line.'")),
                lambda fx: fx.edit_row("R3", file="../sources/rulings.json"),
            ),
            Case(
                "W5 a check row naming no rule",
                fails(
                    ("W5", "R2: 'C9' isn't a rule id in rules.json"), ("W5", "rules.json's C1 comes from no check row")
                ),
                lambda fx: fx.edit_row("R2", line="C9"),
            ),
            Case(
                "W5 rules.json entries that aren't rules",
                fails(("W5", "<skill>/rules.json: isn't a list of id, rule, fix: 'str' object has no attribute 'get'")),
                lambda fx: fx.write("rules.json", json.dumps(["C1"])),
            ),
            Case(
                "W6 no check script names the rule",
                fails(("W6", "no check script names C1")),
                lambda fx: fx.write("scripts/check_sum.py", "#!/bin/sh\n", 0o755),
            ),
            Case(
                "W6 the script naming the rule named only in an input",
                fails(("W6", "skill.json runs no script that names C1")),
                lambda fx: fx.flow(
                    lambda flow: flow.update(
                        inputs=[{"name": "notes", "must": "a file scripts/check_sum.py can read"}],
                        steps=[flow["steps"][0], {"type": "script", "cmd": "true"}],
                    )
                ),
            ),
            Case(
                "W7 a check script that can't run",
                fails(("W7", "scripts/check_sum.py has no #! line or isn't executable")),
                lambda fx: fx.write("scripts/check_sum.py", CHECK),
            ),
            Case(
                "W8 a check script with no tests",
                fails(("W8", "no test names C1"), ("W8", "scripts/check_sum.py has no tests/test_check_sum.py")),
                lambda fx: (fx.skill / "tests" / "test_check_sum.py").unlink(),
            ),
            Case(
                "a stage that isn't sort or written",
                ["usage: check_sort.py sort|written <sources folder> <skill folder>"],
                args=["lint", "a", "b"],
            ),
        ]

        # Act
        results = self.act_rows(cases)

        # Assert
        self.assert_rows(cases, results, 1)


if __name__ == "__main__":
    unittest.main()
