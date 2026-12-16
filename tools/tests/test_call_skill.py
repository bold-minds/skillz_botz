# Copyright 2026 Bold Minds
"""Unit tests for tools/call_skill.py: each case of call_skill_cases.json, then all a run prints, and tells claude.

Every case's folder also holds the two scripts of call_skill_files/: a stand-in claude, and a check that says what the
case's says.txt has for each time it runs. `<root>` is the folder.
"""

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tools import call_skill

CASES = json.loads(Path(__file__).with_name("call_skill_cases.json").read_text(encoding="utf-8"))
SCRIPTS = Path(__file__).with_name("call_skill_files")
STAND_INS = {
    "bin/claude": (SCRIPTS / "claude").read_text(encoding="utf-8"),
    "check.sh": (SCRIPTS / "check.sh").read_text(encoding="utf-8"),
}


def put(root: Path, case: dict[str, Any]) -> None:
    """Write the two scripts and the case's files, each one runnable, less what is gone."""
    for name, held in (STAND_INS | case["files"]).items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(held if isinstance(held, str) else json.dumps(held), encoding="utf-8")
        (root / name).chmod(0o755)
    for name in case.get("gone", []):
        (root / name).unlink()


def run(root: Path, given: list[str]) -> tuple[int, list[str], list[list[str]]]:
    """Run call() on the folder's skill; gives the exit code, the lines, and each session and prompt claude got."""
    printed: list[str] = []
    claude = shutil.which("claude", path=root / "bin")
    pairs = [pair.replace("<root>", str(root)) for pair in given]
    code = call_skill.call(root / "skill", pairs, claude, root, printed.append)
    logs = [log.read_text(encoding="utf-8").replace(str(root), "<root>") for log in root.glob("bin/claude.log")]
    prompts = [json.loads(line) for log in logs for line in log.splitlines()]
    return code, [line.replace(str(root), "<root>") for line in printed], prompts


class TestCall(unittest.TestCase):
    """call() runs a skill's steps and prints each line as it happens."""

    maxDiff = None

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

    def test_call_succeeds_with_more_lines_than_a_fix_gets(self) -> None:
        """A fix gets the first hundred lines and the count, and all of them print: too many to write out as data."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            workflow = {"inputs": [], "steps": [{"type": "script", "cmd": "./many.sh", "fix": "work.md"}]}
            many = "#!/bin/sh\nseq 101\ntest -e bin/claude.log && echo FAILS: 0 && exit\necho FAILS: 101\nexit 1\n"
            files = {"skill/skill.json": workflow, "skill/work.md": "Rule the rows.\n", "many.sh": many}
            put(Path(folder), {"files": files})

            # Act
            code, printed, prompts = run(Path(folder), [])

            # Assert
            numbers = [f"  {number}" for number in range(1, 102)]
            failed = ["step 1 script: ./many.sh: fail", *numbers, "  FAILS: 101"]
            fixed = ["  fix: claude work.md: done, session s1; model sonnet, $0.250"]
            passed = ["step 1 script: ./many.sh: success", *numbers, "  FAILS: 0", "call-skill: success"]
            self.assertEqual((code, printed), (0, failed + fixed + passed))
            told = [prompt.partition("then stop:\n\n")[2].splitlines() for _, prompt in prompts]
            self.assertEqual(told, [[*(str(number) for number in range(1, 101)), "FAILS: 101"]])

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
    """main() runs the skill named on the command line, in the folder it is in."""

    def test_main_succeeds(self) -> None:
        """The lines print, and the exit code is the run's."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            case = CASES["runs"]["script steps run in order, each with its lines under it"]
            put(Path(folder), case)
            printed = io.StringIO()

            # Act
            with contextlib.chdir(folder), contextlib.redirect_stdout(printed):
                code = call_skill.main(["skill"])

            # Assert
            self.assertEqual((code, printed.getvalue().splitlines()), (0, case["prints"]))


if __name__ == "__main__":
    unittest.main()
