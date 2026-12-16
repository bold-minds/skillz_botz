# Copyright 2026 Bold Minds
"""Unit tests for scripts/check_scripts.py: each case of check_scripts_cases.json, then all main() prints."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

from rule_line import SKILL, line

from tools.tests.case_folder import put, run

sys.path.insert(0, str(SKILL / "scripts"))

import check_scripts

CASES = json.loads(Path(__file__).with_name("check_scripts_cases.json").read_text(encoding="utf-8"))


class TestMain(unittest.TestCase):
    """main() prints a line per broken rule, then the count."""

    def test_main_succeeds(self) -> None:
        """Rules that cover every unit print the zero count."""
        for name, files in CASES["passes"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                put(Path(folder), files)

                # Act
                result = run(check_scripts.main, Path(folder), "<root>")

                # Assert
                self.assertEqual(result, (0, "FAILS: 0\n"))

    def test_main_fails(self) -> None:
        """A broken rule prints its id, where it broke, what it says and its fix, then the count."""
        for name, case in CASES["breaks"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                put(Path(folder), case["files"])

                # Act
                result = run(check_scripts.main, Path(folder), "<root>")

                # Assert
                self.assertEqual(result, (1, f"{line(case['broken'])}FAILS: 1\n"))

    def test_main_fails_with_rules_it_cant_read(self) -> None:
        """Rules that can't be read print no count, since what else is broken isn't known."""
        for name, files in CASES["unread"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                put(Path(folder), files)

                # Act
                result = run(check_scripts.main, Path(folder), "<root>")

                # Assert
                self.assertEqual(result, (1, line("S1 <root>/old-rules.json")))


if __name__ == "__main__":
    unittest.main()
