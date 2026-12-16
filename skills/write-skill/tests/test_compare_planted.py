# Copyright 2026 Bold Minds
"""Unit tests for compare_planted.py: each case of compare_planted_cases.json, then all main() prints.

Every case is the finished run at the top of the JSON, with the rows and rulings the case names in place of its own, and
the same for what is printed.
"""

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

import compare_planted

from tools.tests.case_folder import put, run

CASES = json.loads(Path(__file__).with_name("compare_planted_cases.json").read_text(encoding="utf-8"))


def put_run(root: Path, case: dict[str, Any]) -> None:
    """Write the files of a case's run."""
    put(
        root,
        {
            "planted.json": CASES["planted"],
            "sources/sentences.json": list((CASES["rows"] | case.get("rows", {})).values()),
            "sources/rulings.json": CASES["rulings"] | case.get("rulings", {}),
            "out/rules.json": CASES["rules"],
        },
    )


def printed(case: dict[str, Any]) -> str:
    """Give the lines of a case, before the count."""
    return "".join(f"{line}\n" for line in (CASES["prints"] | case.get("prints", {})).values())


class TestMain(unittest.TestCase):
    """main() prints a line per planted rule, or pair, then the count."""

    def test_main_succeeds(self) -> None:
        """A run that did what each kind asks prints the zero count."""
        for name, case in CASES["passes"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                put_run(Path(folder), case)

                # Act
                result = run(compare_planted.main, Path(folder), "<root>/planted.json <root>/sources <root>/out")

                # Assert
                self.assertEqual(result, (0, f"{printed(case)}FAILS: 0\n"))

    def test_main_fails(self) -> None:
        """A planted rule that went elsewhere, or was never listed, prints FAIL."""
        for name, case in CASES["breaks"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                put_run(Path(folder), case)

                # Act
                result = run(compare_planted.main, Path(folder), "<root>/planted.json <root>/sources <root>/out")

                # Assert
                self.assertEqual(result, (1, f"{printed(case)}FAILS: 1\n"))


if __name__ == "__main__":
    unittest.main()
