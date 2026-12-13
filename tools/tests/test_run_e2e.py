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
from dataclasses import dataclass, field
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

ROWS = json.dumps({"rows": [{"id": "R1", "source": "words.md:1", "text": "Keep it short.", "goes_to": "check"}]})
OUTPUT = {"out/SKILL.md": "Keep it Short.\n", "sources/rulings.json": ROWS}
SUCCESS = "call-skill: success\n"


@dataclass
class MetCase:
    """A row for met(): the run's files and printed text, an expectation, and the verdict."""

    name: str
    expect: dict[str, Any]
    verdict: tuple[bool, str]
    files: dict[str, str] = field(default_factory=lambda: dict(OUTPUT))
    printed: str = SUCCESS


class TestMet(unittest.TestCase):
    """met(): judge one expectation against a run's output."""

    def act_rows(self, cases: list[MetCase]) -> list[tuple[bool, str]]:
        """Write each row's output in its own folder and judge its expectation.

        Returns:
            Each verdict.

        """
        results = []
        for case in cases:
            work = Path(self.enterContext(tempfile.TemporaryDirectory()))
            for name, text in case.files.items():
                (work / name).parent.mkdir(parents=True, exist_ok=True)
                (work / name).write_text(text, encoding="utf-8")
            results.append(run_e2e.met(work, case.printed, case.expect))
        return results

    def assert_rows(self, cases: list[MetCase], results: list[tuple[bool, str]]) -> None:
        """Assert each row's verdict."""
        for case, verdict in zip(cases, results, strict=True):
            with self.subTest(case.name):
                self.assertEqual(verdict, case.verdict)

    def test_met_succeeds(self) -> None:
        """Every kind holds on an output that meets it."""
        # Arrange
        cases = [
            MetCase("printed", {"kind": "printed", "text": "call-skill: success"}, (True, "printed")),
            MetCase("a file there", {"kind": "file", "glob": "out/SKILL.md"}, (True, "found ['out/SKILL.md']")),
            MetCase("a file not there", {"kind": "file", "glob": "out/*.py", "exists": False}, (True, "found []")),
            MetCase(
                "a text found", {"kind": "text", "glob": "out/*", "regex": "(?i)short"}, (True, "in ['out/SKILL.md']")
            ),
            MetCase(
                "a text not found",
                {"kind": "text", "glob": "out/*", "regex": "Tuesday", "found": False},
                (True, "in []"),
            ),
            MetCase(
                "a row by its text",
                {"kind": "row", "has": "Keep it", "goes_to": ["check"]},
                (True, "R1 goes to 'check'"),
            ),
            MetCase(
                "a row by its source",
                {"kind": "row", "has": "words.md", "field": "source", "goes_to": ["teach", "check"]},
                (True, "R1 goes to 'check'"),
            ),
        ]

        # Act
        results = self.act_rows(cases)

        # Assert
        self.assert_rows(cases, results)

    def test_met_fails(self) -> None:
        """Every kind fails on an output that doesn't meet it, saying what it found."""
        # Arrange
        cases = [
            MetCase(
                "not printed", {"kind": "printed", "text": "call-skill: success"}, (False, "not printed"), printed=""
            ),
            MetCase("a file not there", {"kind": "file", "glob": "out/x.md"}, (False, "found []")),
            MetCase(
                "a file there", {"kind": "file", "glob": "out/*.md", "exists": False}, (False, "found ['out/SKILL.md']")
            ),
            MetCase("a text not found", {"kind": "text", "glob": "out/*", "regex": "Tuesday"}, (False, "in []")),
            MetCase(
                "a text found",
                {"kind": "text", "glob": "out/*", "regex": "Short", "found": False},
                (False, "in ['out/SKILL.md']"),
            ),
            MetCase("no such row", {"kind": "row", "has": "Nope", "goes_to": ["check"]}, (False, "no such row")),
            MetCase(
                "no rulings", {"kind": "row", "has": "Keep", "goes_to": ["check"]}, (False, "no such row"), files={}
            ),
            MetCase(
                "a row elsewhere", {"kind": "row", "has": "Keep", "goes_to": ["drop"]}, (False, "R1 goes to 'check'")
            ),
            MetCase("a kind it doesn't have", {"kind": "mood"}, (False, "unknown kind 'mood'")),
        ]

        # Act
        results = self.act_rows(cases)

        # Assert
        self.assert_rows(cases, results)


@dataclass
class MainCase:
    """A row for main(): the cases on disk, the arguments, and what comes out."""

    name: str
    lines: list[str]
    code: int
    cases: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    named: list[str] = field(default_factory=list)
    printed: str = SUCCESS
    calls: int = 0
    files: dict[str, str] = field(default_factory=dict)
    args: list[str] | None = None


class TestMain(unittest.TestCase):
    """main(): run a skill's cases and judge each."""

    def act_rows(self, cases: list[MainCase]) -> list[tuple[list[str], int, list[list[str]], dict[str, str], Path]]:
        """Write each row's cases, then run main with call_skill.py faked and the repo's root in the row's folder.

        Returns:
            Each row's printed lines, exit code, the faked calls' arguments, the files left in .e2e, and its root.

        """
        results = []
        for case in cases:
            root = Path(self.enterContext(tempfile.TemporaryDirectory()))
            skill = root / "skills" / "do-thing"
            for name, expect in case.cases.items():
                folder = skill / "tests" / "e2e" / name
                (folder / "inputs" / "sources").mkdir(parents=True)
                (folder / "inputs" / "sources" / "job.md").write_text("A job.\n", encoding="utf-8")
                spec = {"inputs": {"sources": "sources", "out": "out"}, "expect": expect}
                (folder / "case.json").write_text(json.dumps(spec), encoding="utf-8")
            done = subprocess.CompletedProcess([], 0, stdout=case.printed, stderr="")
            out = io.StringIO()
            with (
                mock.patch.object(run_e2e, "ROOT", root),
                mock.patch.object(run_e2e.subprocess, "run", return_value=done) as fake,
                contextlib.redirect_stdout(out),
            ):
                code = run_e2e.main(case.args if case.args is not None else [str(skill), *case.named])
            left = {
                str(path.relative_to(root / ".e2e")): path.read_text(encoding="utf-8")
                for path in sorted((root / ".e2e").rglob("*.*"))
                if path.suffix in {".log", ".txt"}
            }
            calls = [call.args[0] for call in fake.call_args_list]
            results.append((out.getvalue().splitlines(), code, calls, left, root))
        return results

    def assert_rows(
        self, cases: list[MainCase], results: list[tuple[list[str], int, list[list[str]], dict[str, str], Path]]
    ) -> None:
        """Assert each row's lines, exit code, calls to call_skill.py and the files it left."""
        for case, (lines, code, calls, left, root) in zip(cases, results, strict=True):
            with self.subTest(case.name):
                tool = str(root / "tools" / "call_skill.py")
                skill = str((root / "skills" / "do-thing").resolve())
                expected_calls = [[tool, skill, "sources=sources", "out=out"]] * case.calls
                expected_lines = [line.replace("<skill>", str(root / "skills" / "do-thing")) for line in case.lines]
                self.assertEqual((lines, code, calls, left), (expected_lines, case.code, expected_calls, case.files))

    def test_main_succeeds(self) -> None:
        """Every case runs on its own copy of its inputs, side by side, and passes."""
        # Arrange
        ran = {"kind": "printed", "text": "success", "why": "it ran"}
        copied = {"kind": "file", "glob": "sources/job.md", "why": "inputs copied"}
        cases = [
            MainCase(
                "every case",
                ["PASS it ran", "e2e: new: 1 of 1 passed", "PASS inputs copied", "e2e: old: 1 of 1 passed"],
                0,
                cases={"new": [ran], "old": [copied]},
                calls=2,
                files={
                    "do-thing/new/call.log": SUCCESS,
                    "do-thing/new/eval.txt": "PASS it ran\ne2e: new: 1 of 1 passed\n",
                    "do-thing/old/call.log": SUCCESS,
                    "do-thing/old/eval.txt": "PASS inputs copied\ne2e: old: 1 of 1 passed\n",
                },
            ),
            MainCase(
                "a named case alone",
                ["PASS it ran", "e2e: new: 1 of 1 passed"],
                0,
                cases={"new": [ran], "old": [copied]},
                named=["new"],
                calls=1,
                files={
                    "do-thing/new/call.log": SUCCESS,
                    "do-thing/new/eval.txt": "PASS it ran\ne2e: new: 1 of 1 passed\n",
                },
            ),
        ]

        # Act
        results = self.act_rows(cases)

        # Assert
        self.assert_rows(cases, results)

    def test_main_fails(self) -> None:
        """A case that misses an expectation, expects nothing, or isn't there fails the run."""
        # Arrange
        stopped = "call-skill: fail at step 2\n"
        empty = "FAIL the case expects something: case.json's expect is empty"
        cases = [
            MainCase(
                "an expectation missed, and one with no why",
                ["FAIL it ran: not printed", "FAIL printed: not printed", "e2e: new: 0 of 2 passed"],
                1,
                cases={
                    "new": [
                        {"kind": "printed", "text": "call-skill: success", "why": "it ran"},
                        {"kind": "printed", "text": "x"},
                    ]
                },
                printed=stopped,
                calls=1,
                files={
                    "do-thing/new/call.log": stopped,
                    "do-thing/new/eval.txt": "".join(
                        f"{line}\n"
                        for line in ["FAIL it ran: not printed", "FAIL printed: not printed", "e2e: new: 0 of 2 passed"]
                    ),
                },
            ),
            MainCase(
                "a case that expects nothing",
                [empty, "e2e: new: 0 of 1 passed"],
                1,
                cases={"new": []},
                calls=1,
                files={
                    "do-thing/new/call.log": SUCCESS,
                    "do-thing/new/eval.txt": f"{empty}\ne2e: new: 0 of 1 passed\n",
                },
            ),
            MainCase("no cases", ["e2e: <skill> has no cases in <skill>/tests/e2e"], 1),
            MainCase("no skill folder", ["usage: run_e2e.py <skill folder> [<case> ...]"], 1, args=[]),
        ]

        # Act
        results = self.act_rows(cases)

        # Assert
        self.assert_rows(cases, results)


if __name__ == "__main__":
    unittest.main()
