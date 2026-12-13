# Copyright 2026 Bold Minds
"""run_e2e.py: a case's output is judged against each expectation; the run itself is a stand-in for call_skill.py."""

import contextlib
import importlib.util
import io
import json
import subprocess  # ruff: ignore[suspicious-subprocess-import]: only its CompletedProcess, to fake a run
import sys
import tempfile
import unittest
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest import mock

if TYPE_CHECKING:
    from types import ModuleType

HERE = Path(__file__).resolve().parents[1]


def load() -> ModuleType:
    """Import run_e2e.py by its path.

    Returns:
        The module.

    Raises:
        ImportError: when the script can't be found.

    """
    spec = importlib.util.spec_from_file_location("run_e2e", HERE / "run_e2e.py")
    if spec is None or spec.loader is None:
        raise ImportError(HERE)
    module = importlib.util.module_from_spec(spec)
    sys.modules["run_e2e"] = module
    spec.loader.exec_module(module)
    return module


run_e2e = load()

ROWS = {"rows": [{"id": "R1", "source": "words.md:1", "text": "Keep it short.", "goes_to": "check"}]}

# each expectation, a work folder that meets it, and what is printed when it isn't met in an empty folder
KINDS: list[tuple[str, dict[str, Any], str]] = [
    ("printed", {"kind": "printed", "text": "call-skill: success"}, "not printed"),
    ("file exists", {"kind": "file", "glob": "out/SKILL.md"}, "found []"),
    ("text found", {"kind": "text", "glob": "out/*.md", "regex": "(?i)short"}, "in []"),
    ("row goes to", {"kind": "row", "has": "Keep it", "goes_to": ["check"]}, "no such row"),
    ("row by source", {"kind": "row", "has": "words.md", "field": "source", "goes_to": ["check"]}, "no such row"),
    ("unknown kind", {"kind": "mood"}, "unknown kind 'mood'"),
]


class E2eTest(unittest.TestCase):
    """A run's folder, built fresh for each test."""

    def setUp(self) -> None:
        """Make the folder."""
        self.tmp = tempfile.TemporaryDirectory()
        self.work = Path(self.tmp.name)

    def tearDown(self) -> None:
        """Remove the folder."""
        self.tmp.cleanup()

    def fill(self) -> None:
        """Write an output every expectation in KINDS but the unknown kind meets."""
        (self.work / "out").mkdir()
        (self.work / "out" / "SKILL.md").write_text("Keep it Short.\n", encoding="utf-8")
        (self.work / "sources").mkdir()
        (self.work / "sources" / "rulings.json").write_text(json.dumps(ROWS), encoding="utf-8")


class TestMet(E2eTest):
    """Each kind of expectation passes on an output that meets it and fails on one that doesn't."""

    def test_met(self) -> None:
        """Every kind holds on a filled folder."""
        self.fill()
        for name, expect, _ in KINDS[:-1]:
            with self.subTest(name):
                self.assertTrue(run_e2e.met(self.work, "call-skill: success\n", expect)[0])

    def test_not_met(self) -> None:
        """Every kind fails on an empty folder, saying what it found."""
        for name, expect, found in KINDS:
            with self.subTest(name):
                self.assertEqual(run_e2e.met(self.work, "", expect), (False, found))

    def test_absence_expected(self) -> None:
        """`exists` false and `found` false pass when nothing matches, and fail naming what does."""
        no_file = {"kind": "file", "glob": "out/*.py", "exists": False}
        no_text = {"kind": "text", "glob": "out/*", "regex": "Tuesday", "found": False}
        self.assertEqual((run_e2e.met(self.work, "", no_file)[0], run_e2e.met(self.work, "", no_text)[0]), (True, True))
        self.fill()
        (self.work / "out" / "a.py").write_text("Tuesday\n", encoding="utf-8")
        self.assertEqual(run_e2e.met(self.work, "", no_file), (False, "found ['out/a.py']"))
        self.assertEqual(run_e2e.met(self.work, "", no_text), (False, "in ['out/a.py']"))

    def test_row_in_the_wrong_place(self) -> None:
        """A row that goes elsewhere names where it went."""
        self.fill()
        expect = {"kind": "row", "has": "Keep it", "goes_to": ["teach", "drop"]}
        self.assertEqual(run_e2e.met(self.work, "", expect), (False, "R1 goes to 'check'"))


class TestRun(E2eTest):
    """A case runs on a copy of its inputs, and its verdicts are printed and kept."""

    @staticmethod
    def make_case(skill: Path, name: str, expect: list[dict[str, Any]]) -> None:
        """Write a case: its inputs and its case.json."""
        case = skill / "tests" / "e2e" / name
        (case / "inputs" / "sources").mkdir(parents=True)
        (case / "inputs" / "sources" / "job.md").write_text("A job.\n", encoding="utf-8")
        spec = {"inputs": {"sources": "sources", "out": "out"}, "expect": expect}
        (case / "case.json").write_text(json.dumps(spec), encoding="utf-8")

    def run_main(self, *args: str, printed: str = "call-skill: success\n") -> tuple[list[str], int, list[list[str]]]:
        """Run main with call_skill.py faked, the repo's root in the temporary folder.

        Returns:
            The printed lines, the exit code, and each faked call's arguments.

        """
        done = subprocess.CompletedProcess([], 0, stdout=printed, stderr="")
        out = io.StringIO()
        with (
            mock.patch.object(run_e2e, "ROOT", self.work),
            mock.patch.object(run_e2e.subprocess, "run", return_value=done) as fake,
            contextlib.redirect_stdout(out),
        ):
            code = run_e2e.main(list(args))
        return out.getvalue().splitlines(), code, [call.args[0] for call in fake.call_args_list]

    def test_every_case_runs_and_passes(self) -> None:
        """Each case runs in its own .e2e folder with its inputs; call.log and eval.txt stay there."""
        skill = self.work / "skills" / "do-thing"
        self.make_case(skill, "new", [{"kind": "printed", "text": "success", "why": "it ran"}])
        self.make_case(skill, "old", [{"kind": "file", "glob": "sources/job.md", "why": "inputs copied"}])
        lines, code, calls = self.run_main(str(skill))
        self.assertEqual(
            (lines, code),
            (["PASS it ran", "e2e: new: 1 of 1 passed", "PASS inputs copied", "e2e: old: 1 of 1 passed"], 0),
        )
        tool = str(self.work / "tools" / "call_skill.py")
        self.assertEqual(calls, [[tool, str(skill.resolve()), "sources=sources", "out=out"]] * 2)
        run = self.work / ".e2e" / "do-thing" / "new"
        self.assertEqual((run / "call.log").read_text(encoding="utf-8"), "call-skill: success\n")
        self.assertEqual((run / "eval.txt").read_text(encoding="utf-8"), "PASS it ran\ne2e: new: 1 of 1 passed\n")

    def test_a_named_case_runs_alone_and_fails(self) -> None:
        """Only the named case runs; an unmet expectation fails it and the run exits 1."""
        skill = self.work / "skills" / "do-thing"
        self.make_case(skill, "new", [{"kind": "printed", "text": "call-skill: success", "why": "it ran"}])
        self.make_case(skill, "old", [])
        lines, code, calls = self.run_main(str(skill), "new", printed="call-skill: fail at step 2\n")
        self.assertEqual((lines, code, len(calls)), (["FAIL it ran: not printed", "e2e: new: 0 of 1 passed"], 1, 1))

    def test_a_case_that_expects_nothing_fails(self) -> None:
        """An empty expect list fails rather than pass as 0 of 0; an expectation with no why is named by its kind."""
        skill = self.work / "skills" / "do-thing"
        self.make_case(skill, "empty", [])
        self.make_case(skill, "terse", [{"kind": "printed", "text": "nope"}])
        lines, code, _ = self.run_main(str(skill))
        self.assertEqual(
            (lines, code),
            (
                [
                    "FAIL the case expects something: case.json's expect is empty",
                    "e2e: empty: 0 of 1 passed",
                    "FAIL printed: not printed",
                    "e2e: terse: 0 of 1 passed",
                ],
                1,
            ),
        )

    def test_no_cases(self) -> None:
        """A skill with no cases says so."""
        skill = self.work / "skills" / "do-thing"
        lines, code, _ = self.run_main(str(skill))
        self.assertEqual((lines, code), ([f"e2e: {skill} has no cases in {skill / 'tests' / 'e2e'}"], 1))

    def test_no_arguments(self) -> None:
        """No skill folder prints the usage."""
        self.assertEqual(self.run_main()[:2], (["usage: run_e2e.py <skill folder> [<case> ...]"], 1))


if __name__ == "__main__":
    unittest.main()
