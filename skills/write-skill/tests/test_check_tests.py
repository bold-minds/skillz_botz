# Copyright 2026 Bold Minds
"""Unit tests for scripts/check_tests.py: a written skill with its tests in a fresh folder, then all main() prints.

The skill's check is scripts/blank.py and its tests scripts/blank_tests.py, filled in, and they are run for real.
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
CHECK, TESTS = "scripts/check_word.py", "tests/test_check_word.py"

# The written skill: its reply is `good`, and the input `seen` names a file that is there.
BROKEN = """found = []
    if output != ["good"] and not (asks and not output):
        found.append(("B1", "reply"))
    if "seen" in inputs and not Path(inputs["seen"]).is_file():
        found.append(("B2", inputs["seen"]))
    return found"""
FILLED = (SKILL / "scripts" / "blank.py").read_text(encoding="utf-8").replace("raise NotImplementedError", BROKEN)
SKILL_MD = {"SKILL.md": "---\nname: say-word\narguments: [seen]\n---\n"}
UNTESTED = SKILL_MD | {
    "rules.json": json.dumps([{"id": "B1", "rule": "a", "fix": "b"}, {"id": "B2", "rule": "c", "fix": "d"}]),
    CHECK: FILLED,
}

BLANK = (SKILL / "scripts" / "blank_tests.py").read_text(encoding="utf-8")
PASSING = '{"good": ("good", {"seen": "<root>/a.md"}, {"a.md": "a"}), "asks": ("Q1: Which? Pick: a", {}, {})}'
B1 = '"bad": ("bad", {}, {}, [("B1", "reply")])'
B2 = '"gone": ("good", {"seen": "<root>/a.md"}, {}, [("B2", "<root>/a.md")])'


def build(**parts: str) -> dict[str, str]:
    """Build the skill's files; `parts` gives another `succeeds` or `fails` table, shared part `blank`, or check."""
    tables = {"SUCCEEDS:": parts.get("succeeds", PASSING), "FAILS:": parts.get("fails", f"{{{B1}, {B2}}}")}
    lines = [(line.partition(" ")[0], line) for line in parts.get("blank", BLANK).splitlines(keepends=True)]
    filled = [line.replace("= {}", f"= {tables[name]}") if name in tables else line for name, line in lines]
    return UNTESTED | {TESTS: "".join(filled), CHECK: parts.get("check", FILLED)}


# Each case: the skill's files.
PASSES = {
    "every rule has a case": build(),
    "a skill that only starts a workflow has no check": SKILL_MD,
}
# Each case: the skill's files, the rule broken, then where.
BREAKS = {
    "T1: there are no tests": (UNTESTED, "T1", f"{{root}}/{TESTS}"),
    "T1: the tests are another check's": (UNTESTED | {"tests/test_check_old.py": ""}, "T1", f"{{root}}/{TESTS}"),
    "T2: a rule has no case": (build(fails=f"{{{B1}}}"), "T2", "B2"),
    "T2: a rule is only in the other table": (
        build(succeeds=PASSING.replace('"asks"', '"B2"'), fails=f"{{{B1}}}"),
        "T2",
        "B2",
    ),
    "T2: a rule is only in a comment": (build(fails=f"{{{B1}}}  # B2"), "T2", "B2"),
    "T4: no case passes": (build(succeeds="{}"), "T4", f"{{root}}/{TESTS}"),
    "T4: the shared part is changed": (build(blank=f"{BLANK}# more\n"), "T4", f"{{root}}/{TESTS}"),
}
# Each case: the skill's files, then words of what its tests print.
UNPROVEN = {
    "the check misses a rule": (build(check=FILLED.replace('"seen" in inputs', "False")), "test_main_fails) [gone]"),
    "the check fails what is right": (
        build(check=FILLED.replace('["good"]', '["fine"]')),
        "test_main_succeeds) [good]",
    ),
    "the check stops with an error when it is given no inputs, as in the hook": (
        build(check=FILLED.replace('"seen" in inputs and', "")),
        "KeyError: 'seen'",
    ),
    "no broken case is one the hook can meet": (build(fails=f"{{{B2}}}"), "no case in FAILS gives no inputs"),
    "the tests aren't Python": (UNTESTED | {TESTS: "FAILS = {"}, "SyntaxError"),
    "a test of a check that is gone is still there": (
        build() | {"tests/test_old.py": "import check_old\n"},
        "No module named 'check_old'",
    ),
}


def run(root: Path, files: dict[str, str]) -> tuple[int, str]:
    """Write the skill's files and run main() on it; gives the exit code and what it printed."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        code = check_tests.main([str(root)])
    return code, printed.getvalue()


class TestMain(unittest.TestCase):
    """main() prints a line per broken rule, then the count."""

    def test_main_succeeds(self) -> None:
        """Tests that prove every rule print the zero count."""
        for name, files in PASSES.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()

                # Act
                result = run(root, files)

                # Assert
                self.assertEqual(result, (0, "FAILS: 0\n"))

    def test_main_fails(self) -> None:
        """A broken rule prints its id, where it broke, what it says and its fix, then the count."""
        for name, (files, rule, place) in BREAKS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()
                line = f"{rule} {place.format(root=root)}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}\n"

                # Act
                result = run(root, files)

                # Assert
                self.assertEqual(result, (1, f"{line}FAILS: 1\n"))

    def test_main_fails_with_failing_tests(self) -> None:
        """Tests that fail print T3's line, then what they printed, so Claude sees which case, then the count."""
        for name, (files, words) in UNPROVEN.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()
                line = f"T3 {root / TESTS}: {RULES['T3']['rule']}. Fix: {RULES['T3']['fix']}\n"

                # Act
                code, printed = run(root, files)

                # Assert
                self.assertEqual((code, printed[: len(line)], printed[-9:]), (1, line, "FAILS: 1\n"))
                self.assertIn(words, printed)


if __name__ == "__main__":
    unittest.main()
