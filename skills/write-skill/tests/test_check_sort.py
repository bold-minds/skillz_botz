# Copyright 2026 Bold Minds
"""check_sort.py: a good sort and skill pass; each rule fails a broken one with its own id, and only that id."""

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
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
FIXES = {rule_id: rule["fix"] for rule_id, rule in check_sort.RULES.items()}
NAMED = "the folder is 'sum-notes': both one action-object name"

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


class SortTest(unittest.TestCase):
    """A sorted sources folder and the skill written from it, both good, built fresh for each test."""

    def setUp(self) -> None:
        """Build the sources, list and rule their rows, and write the skill."""
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.sources = root / "sources"
        self.sources.mkdir()
        (self.sources / "job.md").write_text("Add every number.\n", encoding="utf-8")
        (self.sources / "words.md").write_text(
            "The total must be right. Explain the sum. I wrote this late.\n", encoding="utf-8"
        )
        self.skill = root / "sum-notes"
        (self.skill / "scripts").mkdir(parents=True)
        with contextlib.redirect_stdout(io.StringIO()):
            check_sort.list_rules.main([str(self.sources), str(self.skill)])
        self.edit_rows(lambda rows: [row | RULINGS[row["id"]] for row in rows])
        (self.skill / "SKILL.md").write_text(SKILL_MD, encoding="utf-8")
        (self.skill / "work-sum.md").write_text(WORK, encoding="utf-8")
        (self.skill / "skill.json").write_text(json.dumps(SKILL_JSON), encoding="utf-8")
        rules = [{"id": "C1", "rule": "the total is right", "fix": "add again"}]
        (self.skill / "rules.json").write_text(json.dumps(rules), encoding="utf-8")
        script = self.skill / "scripts" / "check_sum.py"
        script.write_text(CHECK, encoding="utf-8")
        script.chmod(0o755)
        (self.skill / "tests").mkdir()
        (self.skill / "tests" / "test_check_sum.py").write_text(TEST, encoding="utf-8")

    def tearDown(self) -> None:
        """Remove the temporary folder."""
        self.tmp.cleanup()

    @property
    def rulings(self) -> Path:
        """The rulings file's path."""
        return self.sources / "rulings.json"

    def edit_rows(self, change: Callable[[list[dict[str, Any]]], list[dict[str, Any]]]) -> None:
        """Rewrite the rulings file's rows through a change."""
        data = json.loads(self.rulings.read_text(encoding="utf-8"))
        self.rulings.write_text(json.dumps(data | {"rows": change(data["rows"])}), encoding="utf-8")

    def edit_row(self, row_id: str, **fields: str) -> None:
        """Set fields of one row."""
        self.edit_rows(lambda rows: [row | fields if row["id"] == row_id else row for row in rows])

    def check(self, stage: str) -> tuple[list[str], int]:
        """Run check_sort.py's main on the folders.

        Returns:
            The printed lines and the exit code.

        """
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_sort.main([stage, str(self.sources), str(self.skill)])
        return out.getvalue().splitlines(), code

    def assert_fails(self, stage: str, *fails: tuple[str, str]) -> None:
        """Assert the stage prints exactly these FAIL lines, each with its rule's fix, and exits 1."""
        expected = [f"FAIL {rule}: {what}. Fix: {FIXES[rule]}" for rule, what in fails]
        self.assertEqual(self.check(stage), ([*expected, f"FAILS: {len(fails)}"], 1))


class TestGood(SortTest):
    """A good sort and skill pass."""

    def test_good_sort_and_skill_pass(self) -> None:
        """Both stages print FAILS: 0 and exit 0."""
        for stage in ("sort", "written"):
            with self.subTest(stage=stage):
                self.assertEqual(self.check(stage), (["FAILS: 0"], 0))

    def test_good_stages_print_each_question(self) -> None:
        """A dropped row of the owner's words with a question passes, and both stages print the question."""
        self.edit_row("R4", why="a story the owner told", question="Drop the story? Pick: drop")
        for stage in ("sort", "written"):
            with self.subTest(stage=stage):
                self.assertEqual(self.check(stage), (["FAILS: 0", "Q1: R4: Drop the story? Pick: drop"], 0))

    def test_good_drop_that_repeats_a_kept_row_needs_no_question(self) -> None:
        """A drop whose why names a taught or checked row it repeats passes with no question."""
        for kept in ("R3", "R2"):
            with self.subTest(kept=kept):
                self.edit_row("R4", why=f"repeats {kept}: the same")
                self.assertEqual(self.check("sort"), (["FAILS: 0"], 0))

    def test_good_old_rows_kept(self) -> None:
        """The old skill's sentences listed under `old` each have their row."""
        old = [{"source": "old:SKILL.md:3", "text": "Read it."}]
        added = {"id": "R5", "source": "old:SKILL.md:3", "text": "Read it.", "goes_to": "drop", "why": "not a rule: x"}
        data = json.loads(self.rulings.read_text(encoding="utf-8"))
        self.rulings.write_text(json.dumps({"rows": [*data["rows"], added], "old": old}), encoding="utf-8")
        self.assertEqual(self.check("sort"), (["FAILS: 0"], 0))


class TestBrokenSort(SortTest):
    """Each S rule fails a broken sort."""

    def test_broken_s1_no_rulings_file(self) -> None:
        """A missing rulings file can't be read."""
        self.rulings.unlink()
        error = f"[Errno 2] No such file or directory: '{self.rulings}'"
        self.assert_fails("sort", ("S1", f"{self.rulings} can't be read as rows: {error}"))

    def test_broken_s1_rows_not_a_list(self) -> None:
        """Rows that aren't a list of rows."""
        self.rulings.write_text(json.dumps({"rows": ["R1"]}), encoding="utf-8")
        self.assert_fails("sort", ("S1", f"{self.rulings}: rows isn't a list of rows"))

    def test_broken_s2_row_taken_out(self) -> None:
        """A sentence of the sources with no row."""
        self.edit_rows(lambda rows: [row for row in rows if row["id"] != "R2"])
        self.assert_fails("sort", ("S2", "no row for words.md:1: 'The total must be right.'"))

    def test_broken_s2_text_changed(self) -> None:
        """A row whose text no longer matches its sentence."""
        self.edit_row("R2", text="The total.")
        self.assert_fails("sort", ("S2", "no row for words.md:1: 'The total must be right.'"))

    def test_broken_s3_unruled(self) -> None:
        """A row with no place."""
        self.edit_row("R1", goes_to="")
        self.assert_fails("sort", ("S3", "R1 goes to ''"))

    def test_broken_s4_no_why(self) -> None:
        """A row with no why."""
        self.edit_row("R1", why=" ")
        self.assert_fails("sort", ("S4", "R1 has no why"))

    def test_broken_s5_owner_drop_without_question(self) -> None:
        """A drop of the owner's words that isn't excused and asks nothing."""
        self.edit_row("R4", why="a story the owner told")
        self.assert_fails("sort", ("S5", "R4 drops the owner's words with no question"))

    def test_broken_s5_repeats_no_kept_row(self) -> None:
        """A drop said to repeat a row that is missing, or dropped itself, still needs a question."""
        for repeated in ("R99", "R4"):
            with self.subTest(repeated=repeated):
                self.edit_row("R4", why=f"repeats {repeated}: the same")
                self.assert_fails("sort", ("S5", "R4 drops the owner's words with no question"))

    def test_broken_s2_old_row_taken_out(self) -> None:
        """A sentence of the old skill, listed under `old`, with no row."""
        data = json.loads(self.rulings.read_text(encoding="utf-8"))
        old = [{"source": "old:SKILL.md:3", "text": "Read it."}]
        self.rulings.write_text(json.dumps(data | {"old": old}), encoding="utf-8")
        self.assert_fails("sort", ("S2", "no row for old:SKILL.md:3: 'Read it.'"))

    def test_broken_s5_question_without_pick(self) -> None:
        """A question with no pick."""
        self.edit_row("R4", why="a story the owner told", question="Drop the story?")
        self.assert_fails("sort", ("S5", "R4 drops the owner's words with no question"))

    def test_broken_s6_added_row(self) -> None:
        """Added rows need an A id, a source and a text."""
        bad = [
            {"id": "X1", "source": "job", "text": "a rule", "goes_to": "teach", "why": "w"},
            {"id": "A1", "source": "", "text": "a rule", "goes_to": "teach", "why": "w"},
        ]
        self.edit_rows(lambda rows: rows + bad)
        self.assert_fails(
            "sort",
            ("S6", "added row X1 needs an id A<n>, a source and a text"),
            ("S6", "added row A1 needs an id A<n>, a source and a text"),
        )


class TestBrokenSkill(SortTest):
    """Each W rule fails a broken skill."""

    def test_broken_w1_name(self) -> None:
        """A name that isn't the folder's."""
        (self.skill / "SKILL.md").write_text(SKILL_MD.replace("name: sum-notes", "name: other"), encoding="utf-8")
        self.assert_fails("written", ("W1", f"SKILL.md's name is 'other', {NAMED}"))

    def test_broken_w1_no_frontmatter(self) -> None:
        """A SKILL.md with no frontmatter has no name and no description."""
        (self.skill / "SKILL.md").write_text("# Sum notes\n\nRun call_skill.py.\n", encoding="utf-8")
        self.assert_fails(
            "written",
            ("W1", f"SKILL.md's name is None, {NAMED}"),
            ("W1", "SKILL.md has no description"),
        )

    def test_broken_w2_no_runner(self) -> None:
        """A SKILL.md that doesn't run call_skill.py."""
        text = SKILL_MD.replace("`<this skill's folder>/../../tools/call_skill.py", "`run.py")
        (self.skill / "SKILL.md").write_text(text, encoding="utf-8")
        self.assert_fails("written", ("W2", "SKILL.md doesn't run call_skill.py"))

    def test_broken_w3_schema(self) -> None:
        """A skill.json the schema refuses."""
        flow = SKILL_JSON | {"steps": [{"type": "claude", "cmd": "work-sum.txt"}]}
        (self.skill / "skill.json").write_text(json.dumps(flow), encoding="utf-8")
        what = f"{self.skill / 'skill.json'}: steps/0/cmd: 'work-sum.txt' does not match '\\\\.md$'"
        self.assert_fails("written", ("W3", what), ("W6", "skill.json runs no script that names C1"))

    def test_broken_w3_not_json(self) -> None:
        """A skill.json that isn't JSON."""
        (self.skill / "skill.json").write_text("{", encoding="utf-8")
        what = (
            f"{self.skill / 'skill.json'}: Expecting property name enclosed in double quotes: line 1 column 2 (char 1)"
        )
        self.assert_fails("written", ("W3", what), ("W6", "skill.json runs no script that names C1"))

    def test_broken_w3_named_file_missing(self) -> None:
        """A work file and a script skill.json names, not in the folder."""
        (self.skill / "work-sum.md").unlink()
        (self.skill / "scripts" / "check_sum.py").rename(self.skill / "scripts" / "check_total.py")
        self.assert_fails(
            "written",
            ("W3", f"skill.json names work file work-sum.md, not in {self.skill}"),
            ("W3", f"skill.json names script scripts/check_sum.py, not in {self.skill}"),
            ("W4", "R1: 'work-sum.md' has no line 'Add every number in `{notes}`.'"),
            ("W4", "R3: 'work-sum.md' has no line 'Explain the sum in one line.'"),
            ("W6", "skill.json runs no script that names C1"),
            ("W8", "scripts/check_total.py has no tests/test_check_total.py"),
        )

    def test_broken_w3_cmd_that_wont_split(self) -> None:
        """A script cmd with an unbalanced quote is reported, not a crash."""
        flow = json.loads(json.dumps(SKILL_JSON))
        flow["steps"][1]["cmd"] = "{skill}/scripts/check_sum.py '{notes}"
        (self.skill / "skill.json").write_text(json.dumps(flow), encoding="utf-8")
        self.assert_fails(
            "written",
            ("W3", "skill.json has a cmd that won't split into words: {skill}/scripts/check_sum.py '{notes}"),
            ("W6", "skill.json runs no script that names C1"),
        )

    def test_broken_w3_double_braces(self) -> None:
        """A placeholder left in double braces, in skill.json and in a work file."""
        flow = json.loads(json.dumps(SKILL_JSON))
        flow["steps"][1]["cmd"] = "{skill}/scripts/check_sum.py {{notes}}"
        (self.skill / "skill.json").write_text(json.dumps(flow), encoding="utf-8")
        (self.skill / "work-sum.md").write_text(WORK + "3. Read {{notes}} again.\n", encoding="utf-8")
        self.assert_fails(
            "written",
            ("W3", "skill.json holds a placeholder in double braces"),
            ("W3", "work-sum.md holds a placeholder in double braces"),
        )

    def test_broken_w4_line_not_in_the_skill(self) -> None:
        """A teach row whose line isn't a whole line of SKILL.md or a work file of the skill."""
        cases = {
            "a line the file doesn't hold": ("work-sum.md", "Add every other number."),
            "part of a line": ("work-sum.md", "Add every"),
            "no file": ("", "Explain the sum in one line."),
            "a file outside the skill": ("../sources/rulings.json", "Explain the sum in one line."),
            "a file that teaches nothing": ("rules.json", "Explain the sum in one line."),
        }
        for name, (file, line) in cases.items():
            with self.subTest(name):
                self.edit_row("R3", file=file, line=line)
                self.assert_fails("written", ("W4", f"R3: {file!r} has no line {line!r}"))

    def test_broken_w5_check_row_and_rule_apart(self) -> None:
        """A check row naming no rule, and a rule no check row names."""
        self.edit_row("R2", line="C9")
        self.assert_fails(
            "written",
            ("W5", "R2: 'C9' isn't a rule id in rules.json"),
            ("W5", "rules.json's C1 comes from no check row"),
        )

    def test_broken_w5_rules_not_a_list_of_rules(self) -> None:
        """A rules.json whose entries aren't rules."""
        (self.skill / "rules.json").write_text(json.dumps(["C1"]), encoding="utf-8")
        self.assert_fails(
            "written",
            ("W5", f"{self.skill / 'rules.json'}: isn't a list of id, rule, fix: 'str' object has no attribute 'get'"),
        )

    def test_broken_w6_no_script_names_the_rule(self) -> None:
        """A rule no check script names."""
        (self.skill / "scripts" / "check_sum.py").write_text("#!/bin/sh\n", encoding="utf-8")
        self.assert_fails("written", ("W6", "no check script names C1"))

    def test_broken_w6_script_not_run(self) -> None:
        """A rule named only by a script skill.json doesn't run."""
        (self.skill / "scripts" / "check_sum.py").write_text("#!/bin/sh\n", encoding="utf-8")
        other = self.skill / "scripts" / "check_other.py"
        other.write_text(CHECK, encoding="utf-8")
        other.chmod(0o755)
        self.assert_fails(
            "written",
            ("W6", "skill.json runs no script that names C1"),
            ("W8", "scripts/check_other.py has no tests/test_check_other.py"),
        )

    def test_broken_w6_script_named_but_not_run(self) -> None:
        """A script named only in an input's description isn't run by skill.json."""
        flow = json.loads(json.dumps(SKILL_JSON))
        flow["inputs"][0]["must"] = "a file scripts/check_sum.py can read"
        flow["steps"][1] = {"type": "script", "cmd": "true"}
        (self.skill / "skill.json").write_text(json.dumps(flow), encoding="utf-8")
        self.assert_fails("written", ("W6", "skill.json runs no script that names C1"))

    def test_broken_w8_no_tests(self) -> None:
        """A check script with no test file, and so no test naming its rule."""
        (self.skill / "tests" / "test_check_sum.py").unlink()
        self.assert_fails(
            "written",
            ("W8", "no test names C1"),
            ("W8", "scripts/check_sum.py has no tests/test_check_sum.py"),
        )

    def test_broken_w8_rule_untested(self) -> None:
        """A test file that names no rule."""
        (self.skill / "tests" / "test_check_sum.py").write_text("# test_good\n", encoding="utf-8")
        self.assert_fails("written", ("W8", "no test names C1"))

    def test_broken_w7_not_executable(self) -> None:
        """A check script that can't run."""
        (self.skill / "scripts" / "check_sum.py").chmod(0o644)
        self.assert_fails("written", ("W7", "scripts/check_sum.py has no #! line or isn't executable"))

    def test_broken_written_stage_runs_the_s_rules_too(self) -> None:
        """The written stage fails an unruled row as the sort stage does."""
        self.edit_row("R1", goes_to="")
        self.assert_fails("written", ("S3", "R1 goes to ''"))


class TestUsage(unittest.TestCase):
    """The arguments."""

    def test_wrong_arguments(self) -> None:
        """A stage that isn't sort or written prints the usage."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_sort.main(["lint", "a", "b"])
        self.assertEqual(
            (out.getvalue(), code), ("usage: check_sort.py sort|written <sources folder> <skill folder>\n", 1)
        )


if __name__ == "__main__":
    unittest.main()
