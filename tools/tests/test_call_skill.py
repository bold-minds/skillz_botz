# Copyright 2026 Bold Minds
"""Unit tests for tools/call_skill.py: each case of call_skill_cases.json, then all a run prints, and tells claude.

Every case's folder also holds the two scripts of call_skill_files/: a stand-in claude, and a check that says what the
case's says.txt has for each time it runs. The settings are the JSON's own, so a change to run.json changes no case.
"""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from tools import call_skill
from tools.tests import case_folder

CASES = json.loads(Path(__file__).with_name("call_skill_cases.json").read_text(encoding="utf-8"))
FILES = Path(__file__).with_name("call_skill_files")
STAND_INS = {
    "bin/claude": (FILES / "claude").read_text(encoding="utf-8"),
    "check.sh": (FILES / "check.sh").read_text(encoding="utf-8"),
}


def put(root: Path, case: dict[str, Any]) -> None:
    """Write the two scripts and the case's files, each script runnable, less what is gone."""
    case_folder.put(root, STAND_INS | case["files"])
    for script in (root / "bin" / "claude", *root.glob("*.sh")):
        script.chmod(0o755)
    for name in case.get("gone", []):
        (root / name).unlink()


def run(root: Path, given: list[str]) -> tuple[int, list[str], list[list[str]]]:
    """Run call() on the folder's skill; gives the exit code, the lines, and each session and prompt claude got."""
    printed: list[str] = []
    claude = shutil.which("claude", path=root / "bin")
    pairs = [pair.replace("<root>", str(root)) for pair in given]
    code = call_skill.call(root / "skill", pairs, claude, root, printed.append)
    log = case_folder.there(root).get("bin/claude.log", "")
    prompts = [json.loads(line) for line in log.replace(str(root), "<root>").splitlines()]
    return code, [line.replace(str(root), "<root>") for line in printed], prompts


class TestCall(unittest.TestCase):
    """call() runs a skill's steps and prints each line as it happens."""

    maxDiff = None

    def setUp(self) -> None:
        """Give the settings."""
        self.enterContext(mock.patch.dict(call_skill.DEFAULTS, CASES["settings"]))

    def test_call_succeeds(self) -> None:
        """Every step runs; the lines end with the questions and the success line."""
        for name, case in CASES["runs"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                put(Path(folder), case)

                # Act
                result = run(Path(folder), case["given"])

                # Assert
                self.assertEqual(result, (0, case["prints"], case.get("prompts", [])))

    def test_call_fails(self) -> None:
        """A run that can't start, or a step that fails, prints why and the step it stopped at."""
        for name, case in CASES["stops"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                put(Path(folder), case)

                # Act
                result = run(Path(folder), case["given"])

                # Assert
                self.assertEqual(result, (1, case["prints"], case.get("prompts", [])))


class TestMain(unittest.TestCase):
    """main() runs the skill named on the command line, in the folder it is in, with run.json's settings."""

    def test_main_succeeds(self) -> None:
        """The lines print, and the exit code is the run's."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            case = CASES["runs"]["Claude gets a work file and the inputs, then, in that session, what a check found"]
            put(Path(folder), case)
            path = f"{folder}/bin:{Path(sys.executable).parent}:{os.defpath}"  # never the real claude

            # Act
            with mock.patch.dict(os.environ, {"PATH": path}):
                result = case_folder.run(call_skill.main, Path(folder), "skill doc=<root>/doc.md")

            # Assert
            lines = "".join(f"{line}\n" for line in case["prints"])
            self.assertEqual(result, (0, lines.replace("model m1", f"model {call_skill.DEFAULTS['model']}")))


if __name__ == "__main__":
    unittest.main()
