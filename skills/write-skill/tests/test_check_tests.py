# Copyright 2026 Bold Minds
"""Unit tests for scripts/check_tests.py: a written skill with each test file of check_tests_cases.json.

The skill's tests are run for real, on this repo's own skill_check.
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

import check_tests  # ruff: ignore[module-import-not-at-top-of-file]: needs the path set above

CASES = json.loads(Path(__file__).with_name("check_tests_cases.json").read_text(encoding="utf-8"))
RULES = {rule["id"]: rule for rule in json.loads((SKILL / "rules.json").read_text(encoding="utf-8"))}
TESTS = "tests/check_word.json"
CHECK = f"""# /// script
# requires-python = "==3.14.*"
# dependencies = ["skill-check @ {(SKILL.parents[1] / "skill_check").as_uri()}"]
# ///
import sys
import skill_check

def broken(output, asks, inputs):
    return [] if asks or output == ["good"] else [("B1", "reply")]

if __name__ == "__main__":
    sys.exit(skill_check.main(__file__, broken))
"""


def run(root: Path, files: dict[str, Any]) -> tuple[int, str]:
    """Write the made-up skill with these files and run main() on it; gives the exit code and what it printed."""
    for name, held in ({"scripts/check_word.py": CHECK} | CASES["skill"] | files).items():
        (root / name).parent.mkdir(exist_ok=True)
        (root / name).write_text(held if isinstance(held, str) else json.dumps(held), encoding="utf-8")
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        code = check_tests.main([str(root)])
    return code, printed.getvalue()


class TestMain(unittest.TestCase):
    """main() prints a line for the broken rule, then the count."""

    def test_main_succeeds(self) -> None:
        """Tests that pass print the zero count."""
        for name, files in CASES["passes"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()

                # Act
                result = run(root, files)

                # Assert
                self.assertEqual(result, (0, "FAILS: 0\n"))

    def test_main_fails_with_no_tests(self) -> None:
        """With no tests to run, the line says so, and no count follows."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            root = Path(folder).resolve()

            # Act
            result = run(root, CASES["only another check's tests"])

            # Assert
            line = f"T1 {root / TESTS}: {RULES['T1']['rule']}. Fix: {RULES['T1']['fix']}\n"
            self.assertEqual(result, (1, line))

    def test_main_fails(self) -> None:
        """Tests that fail print T2's line, then what they printed, so Claude sees which case, then the count."""
        for name, case in CASES["fails"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()

                # Act
                code, printed = run(root, case["files"])

                # Assert: what the tests print between the two holds timings and temporary paths
                line = f"T2 {root / TESTS}: {RULES['T2']['rule']}. Fix: {RULES['T2']['fix']}"
                first, *told, last = printed.splitlines()
                self.assertEqual((code, first, last), (1, line, f"FAILS: {case['count']}"))
                self.assertIn(case["says"], "\n".join(told))


if __name__ == "__main__":
    unittest.main()
