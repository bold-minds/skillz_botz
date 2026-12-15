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
FOLDER = "skills/say-word"  # the skill's, in its plugin
CHECK, TESTS = f"{FOLDER}/scripts/check_word.py", f"{FOLDER}/tests/test_check_word.py"

# The written skill: its reply is `good`; the input `seen` names a file that can be read; and `true`, which stands in
# for a linter, is there.
BROKEN = """found = []
    if output != ["good"] and not (asks and not output):
        found.append(("B1", "reply"))
    if "seen" in inputs:
        try:
            Path(inputs["seen"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            found.append(("B2", inputs["seen"]))
    if not shutil.which("true"):
        found.append(("B3", "true"))
    return found"""
BLANK_CHECK = (SKILL / "scripts" / "blank.py").read_text(encoding="utf-8")
FILLED = BLANK_CHECK.replace("raise NotImplementedError", BROKEN).replace("import re\n", "import re\nimport shutil\n")
FRONT = "---\nname: say-word\narguments: [seen]\n---\n"
UNTESTED = {
    f"{FOLDER}/SKILL.md": FRONT,
    f"{FOLDER}/rules.json": json.dumps([{"id": name, "rule": "a", "fix": "b"} for name in ("B1", "B2", "B3")]),
    CHECK: FILLED,
}

BLANK = (SKILL / "scripts" / "blank_tests.py").read_text(encoding="utf-8")
# the cases the skill's tests start from, by their table
TABLES = {
    "SUCCEEDS:": '{"good": ("good", {"seen": "<root>/a.md"}, {"a.md": "a"}), "asks": ("Q1: Which? Pick: a", {}, {})}',
    "FAILS:": """{
    "bad": ("bad", {}, {}, [("B1", "reply")]),
    "gone": ("good", {"seen": "<root>/a.md"}, {}, [("B2", "<root>/a.md")]),
    "not text": ("good", {"seen": "<root>/a.md"}, {"a.md": "\\udcff"}, [("B2", "<root>/a.md")]),
}""",
    "FAILS_BARE:": '{"no linter": ("good", {}, {}, [("B3", "true")])}',
}


def build(check: str = FILLED, after: str = "", **tables: str) -> dict[str, str]:
    """Build the skill's files, with another check, text after its tests' shared part, or another table by its name."""
    cases = TABLES | {f"{name}:": table for name, table in tables.items()}
    lines = [(line.partition(" ")[0], line) for line in BLANK.splitlines(keepends=True)]
    filled = [line.replace("= {}", f"= {cases[name]}") if name in cases else line for name, line in lines]
    return UNTESTED | {TESTS: "".join([*filled, after]), CHECK: check}


# Each case: the skill's files.
PASSES = {
    "every rule has a case": build(),
    "a helper of the skill's, with tests of its own, is left alone": build()
    | {f"{FOLDER}/tests/test_list_words.py": "import not_a_package\n"},
    "a skill that only starts a workflow has nothing to test, even with a check script": {
        f"{FOLDER}/SKILL.md": FRONT.replace("arguments", "metadata: {starts: run.py}\narguments"),
        "run.py": "",
        CHECK: "",
    },
}
# Each case: the skill's files, then the rule broken.
BREAKS = {
    "there are no tests": (UNTESTED, "T1"),
    "the tests are another check's": (UNTESTED | {f"{FOLDER}/tests/test_check_old.py": ""}, "T1"),
    "the shared part is changed": (build(after="# more\n"), "T2"),
}
# Each case: the skill's files, then words of what its tests print.
UNPROVEN = {
    "a rule has no case": (build(FAILS_BARE="{}"), "Items in the second set but not the first:\n'B3'"),
    "a rule's one case is lost to another of the same name": (
        build(FAILS='{"bad": ("bad", {}, {}, [("B1", "reply")]), "bad": ("", {}, {}, [("B2", "reply")])}'),
        "a rule of rules.json has no case in FAILS",
    ),
    "no case passes": (build(SUCCEEDS="{}"), "SUCCEEDS has no case"),
    "no broken case is one a hook can meet": (
        build(FAILS='{"bad": ("bad", {"seen": "<root>/a.md"}, {}, [("B1", "reply"), ("B2", "<root>/a.md")])}'),
        "FAILS has no case without inputs",
    ),
    "the check misses a rule": (build(FILLED.replace('"seen" in inputs', "False")), "test_main_fails) [gone]"),
    "the check fails what is right": (build(FILLED.replace('["good"]', '["fine"]')), "test_main_succeeds) [good]"),
    "the check fails a reply that only says what is missing": (
        build(FILLED.replace("asks and not output", 'asks[:1] == ["Q1: Which? Pick: a"]')),
        "test_main_succeeds_with_hook) [only that seen is missing]",
    ),
    "the check passes when its linter isn't there": (
        build(FILLED.replace('shutil.which("true")', '"true"')),
        "test_main_fails_with_no_linter) [no linter]",
    ),
    "the check stops with an error when it is given no inputs, as in the hook": (
        build(FILLED.replace('if "seen" in inputs', 'if inputs["seen"]')),
        "KeyError: 'seen'",
    ),
    "the check stops with an error on a file that isn't text": (
        build(FILLED.replace("(OSError, UnicodeDecodeError)", "OSError")),
        "UnicodeDecodeError",
    ),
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
        for name, (files, rule) in BREAKS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()
                line = f"{rule} {root / TESTS}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}\n"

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
