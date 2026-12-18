# Copyright 2026 Bold Minds
"""Unit tests for skill_check.testing: a made-up skill's check, run on each test file in testing_cases.json.

A case there that has no `succeeds` or no `fails` uses the one from `right`.
"""

import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from typing import Any

from skill_check import testing

CASES = json.loads(Path(__file__).with_name("testing_cases.json").read_text(encoding="utf-8"))
TESTS = "tests/check_word.json"
# The made-up skill's scripts. Its right reply is one word: the contents of the file `seen` names, or else what the
# command in SAY prints, or else the value of WORD, or else `good`.
CODE = {
    "scripts/beside.py": 'GOOD = "good"\n',
    "scripts/check_word.py": """import os
import subprocess
import sys
from pathlib import Path
import skill_check
from beside import GOOD

def broken(output, asks, inputs):
    word = os.environ.get("WORD", GOOD)
    if "SAY" in os.environ:
        word = subprocess.run([os.environ["SAY"]], capture_output=True, text=True).stdout.strip()
    if "seen" in inputs:
        try:
            word = Path(inputs["seen"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return [("B2", inputs["seen"])]
    only_asks = asks and not output and not asks[0].endswith(": a value")
    return [] if output == [word] or only_asks else [("B1", "reply")]

if __name__ == "__main__" and "IDLE" not in os.environ:
    sys.exit(skill_check.main(__file__, broken))
""",
}
FAILED = re.compile(r"^(?:FAIL|ERROR): (\w+) \(\S+\)(.*)$", re.MULTILINE)  # a test, then the case it fails on
PASSED = r"\A\.{5}\n-+\nRan 5 tests in \S+\n\nOK\n\Z"


class TestMain(unittest.TestCase):
    """main() runs a skill's cases on its check."""

    def run_main(self, root: Path, files: dict[str, Any]) -> tuple[object, str]:
        """Write the made-up skill with these files and run main() on its check; return its exit code and output."""
        for name, held in (CODE | CASES["skill"] | files).items():
            (root / name).parent.mkdir(exist_ok=True)
            (root / name).write_text(held if isinstance(held, str) else json.dumps(held), encoding="utf-8")
        printed = io.StringIO()
        with (
            contextlib.redirect_stdout(printed),
            contextlib.redirect_stderr(printed),
            self.assertRaises(SystemExit) as end,
        ):
            testing.main([str(root / "scripts" / "check_word.py")])
        return end.exception.code, printed.getvalue()

    def test_main_succeeds(self) -> None:
        """A correct check with a case for every rule passes every test."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            files = {TESTS: CASES["right"]}

            # Act
            code, printed = self.run_main(Path(folder), files)

            # Assert
            self.assertEqual(code, 0)
            self.assertRegex(printed, PASSED)

    def test_main_fails(self) -> None:
        """A wrong check, or a rule with no case, fails the tests that reveal it, and no others."""
        for name, case in CASES["fails"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                files = {TESTS: {table: case.get(table, right) for table, right in CASES["right"].items()}}

                # Act
                code, printed = self.run_main(Path(folder), files)

                # Assert: the rest of what unittest prints contains timings and line numbers
                failed = ["".join(found) for found in FAILED.findall(printed)]
                self.assertEqual((code, failed), (1, case["failed"]))
                self.assertIn(case["says"], printed)

    def test_main_fails_with_an_unusable_file(self) -> None:
        """Each problem with the cases file gets a line, and no test runs."""
        for name, case in CASES["unusable"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()

                # Act
                result = self.run_main(root, case["files"])

                # Assert
                self.assertEqual(result, ("\n".join(f"{root / TESTS}: {line}" for line in case["says"]), ""))


if __name__ == "__main__":
    unittest.main()
