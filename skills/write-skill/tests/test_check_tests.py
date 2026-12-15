# Copyright 2026 Bold Minds
"""Unit tests for scripts/check_tests.py: a written skill with its tests in a fresh folder, then all main() prints.

The skill's tests are run for real, on this repo's own skill_check.
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

import check_tests  # ruff: ignore[module-import-not-at-top-of-file]: needs the path set above

RULES = {rule["id"]: rule for rule in json.loads((SKILL / "rules.json").read_text(encoding="utf-8"))}
FOLDER = "skills/say-word"  # the skill's, in its plugin
TESTS = f"{FOLDER}/tests/test_check_word.py"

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
FRONT = "---\nname: say-word\narguments: [seen]\nhooks: scripts/check_word.py --hook\n---\n"
UNTESTED = {
    f"{FOLDER}/SKILL.md": FRONT,
    f"{FOLDER}/rules.json": '[{"id": "B1", "rule": "the reply is `good`", "fix": "reply `good`"}]',
    f"{FOLDER}/scripts/check_word.py": CHECK,
}
CASES = """from skill_check import testing
from skill_check.testing import Case

class TestCheck(testing.CheckTests):
    SUCCEEDS = {"good": Case("good")}
    FAILS = {"bad": Case("bad", breaks=[("B1", "reply")])}
"""
WRITTEN = UNTESTED | {TESTS: CASES}

# Each case: the skill's files.
PASSES = {
    "its tests pass": WRITTEN,
    "a helper of the skill's, with tests of its own, is left alone": WRITTEN
    | {f"{FOLDER}/tests/test_list_words.py": "import not_a_package\n"},
    "an old check script that is kept needs no tests": WRITTEN | {f"{FOLDER}/scripts/check_old.py": "print('OK')\n"},
    "a skill that only starts a workflow has nothing to test, even with a check script": {
        f"{FOLDER}/SKILL.md": FRONT.replace("arguments", "metadata: {starts: run.py}\narguments"),
        "run.py": "",
        f"{FOLDER}/scripts/check_word.py": "",
    },
}
# Each case: the skill's files, then the rule broken.
BREAKS = {
    "there are no tests": (UNTESTED, "T1"),
    "the tests are another check's": (UNTESTED | {f"{FOLDER}/tests/test_check_old.py": CASES}, "T1"),
    "the tests don't run on skill_check": (UNTESTED | {TESTS: "import unittest\n"}, "T2"),
}
# Each case: the skill's files, then words of what its tests print, and how many fail.
UNPROVEN = {
    "a case isn't what the check finds, alone and as the hook": (
        UNTESTED | {TESTS: CASES.replace('Case("bad"', 'Case("good"')},
        "test_check_fails) [bad]",
        2,
    ),
    "a rule has no case": (
        UNTESTED | {TESTS: CASES.replace('"bad": Case("bad", breaks=[("B1", "reply")])', "")},
        "no case in FAILS breaks B1",
        1,
    ),
    "the tests aren't Python": (UNTESTED | {TESTS: f"{CASES}}}"}, "SyntaxError", 1),
}


def run(root: Path, files: dict[str, str]) -> tuple[int, str]:
    """Write the skill's files and run main() on it; gives the exit code and what it printed."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        code = check_tests.main([str(root / FOLDER)])
    return code, printed.getvalue()


class TestMain(unittest.TestCase):
    """main() prints a line for the broken rule, then the count."""

    def test_main_succeeds(self) -> None:
        """Tests that pass print the zero count."""
        for name, files in PASSES.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()

                # Act
                result = run(root, files)

                # Assert
                self.assertEqual(result, (0, "FAILS: 0\n"))

    def test_main_fails(self) -> None:
        """With no tests to run, the line says so, and no count follows."""
        for name, (files, rule) in BREAKS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()
                line = f"{rule} {root / TESTS}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}\n"

                # Act
                result = run(root, files)

                # Assert
                self.assertEqual(result, (1, line))

    def test_main_fails_with_failing_tests(self) -> None:
        """Tests that fail print T3's line, then what they printed, so Claude sees which case, then the count."""
        for name, (files, words, count) in UNPROVEN.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()
                line = f"T3 {root / TESTS}: {RULES['T3']['rule']}. Fix: {RULES['T3']['fix']}\n"

                # Act
                code, printed = run(root, files)

                # Assert: what unittest prints between the two holds timings and temporary paths
                self.assertEqual((code, printed[: len(line)], printed[-9:]), (1, line, f"FAILS: {count}\n"))
                self.assertIn(words, printed)


if __name__ == "__main__":
    unittest.main()
