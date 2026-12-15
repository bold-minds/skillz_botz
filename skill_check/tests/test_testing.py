# Copyright 2026 Bold Minds
"""Unit tests for skill_check.testing: a made-up skill's tests run on its check, then which of them fail."""

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# The made-up skill: its reply is `good`; the input `seen` names a file that can be read; and `true`, which stands in
# for a linter, is there.
CHECK = """import shutil
import sys
from pathlib import Path
import skill_check

def broken(output, asks, inputs):
    found = []
    if output != ["good"] and not (asks and not output):
        found.append(("B1", "reply"))
    if "seen" in inputs:
        try:
            Path(inputs["seen"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            found.append(("B2", inputs["seen"]))
    if not shutil.which("true"):
        found.append(("B3", "true"))
    return found

if __name__ == "__main__":
    sys.exit(skill_check.main(__file__, broken))
"""
GOOD = 'Case("good", {"seen": "<root>/a.md"}, {"a.md": "a"})'
BAD = '"bad": Case("bad", breaks=[("B1", "reply")])'
GONE = '"gone": Case("good", {"seen": "<root>/a.md"}, breaks=[("B2", "<root>/a.md")])'
BINARY = '"binary": Case("good", {"seen": "<root>/a.md"}, {"a.md": "\\udcff"}, [("B2", "<root>/a.md")])'
BARE = '"bare": Case("good", breaks=[("B3", "true")], env={"PATH": ""})'
BOTH = '"both": Case("bad", {"seen": "<root>/a.md"}, breaks=[("B1", "reply"), ("B2", "<root>/a.md")], env={"PATH": ""})'
FAILS = f"{{{BAD}, {GONE}, {BINARY}, {BARE}}}"
SUCCEEDS = f'{{"good": {GOOD}, "asks": Case("Q1: Which? Pick: a")}}'

EVERY_RULE = "test_unproven_succeeds"
PASS, BREAK = "test_check_succeeds", "test_check_fails"
HOOK_PASS, HOOK_BREAK = f"{PASS}_with_hook", f"{BREAK}_with_hook"
UNSEEN = "only that seen is missing"


# The same check, its reply's word in a file beside it, and one whose rules hold a `Missing:` line to more.
BESIDE = CHECK.replace("import skill_check", "import skill_check\nimport words").replace('["good"]', "[words.GOOD]")
STRICT = CHECK.replace("(asks and not output)", '(asks and not output and "a value" not in asks[0])')


def build(check: str = CHECK, succeeds: str = SUCCEEDS, fails: str = FAILS) -> dict[str, str]:
    """Build the skill's files, by their paths, with another check or another table of cases."""
    return {
        "SKILL.md": "---\nname: say-word\narguments: [seen]\n---\n",
        "rules.json": json.dumps([{"id": name, "rule": "a", "fix": "b"} for name in ("B1", "B2", "B3")]),
        "scripts/check_word.py": check,
        "tests/test_check_word.py": "from skill_check import testing\nfrom skill_check.testing import Case\n"
        f"class TestCheck(testing.CheckTests):\n    SUCCEEDS = {succeeds}\n    FAILS = {fails}\n",
    }


# Each case: the skill's files.
PROVEN = {
    "a right check with a case for every rule": build(),
    "a check that imports a file beside it": build(BESIDE) | {"scripts/words.py": 'GOOD = "good"\n'},
    "a case that replaces the one every skill gets": build(
        STRICT, succeeds=f'{SUCCEEDS[:-1]}, "{UNSEEN}": Case("Missing: seen: a path")}}'
    ),
    "a case whose environment names its folder": build(
        CHECK.replace('["good"]', '[os.environ.get("WORD", "good")]').replace("import sys", "import os\nimport sys"),
        succeeds=f'{SUCCEEDS[:-1]}, "named": Case("<root>", env={{"WORD": "<root>"}})}}',
    ),
}
# Each case: the skill's files, then each test that fails, with the case it fails on.
UNPROVEN = {
    "a rule has no case": (build(fails=f"{{{BAD}, {GONE}}}"), {(EVERY_RULE, "")}),
    "a rule's one case is lost to another of the same name": (
        build(fails=f"{{{BARE}, {GONE}, {BAD}, {BAD.replace('bad', 'gone', 1)}}}"),
        {(EVERY_RULE, "")},
    ),
    "no case passes": (build(succeeds="{}"), {(EVERY_RULE, "")}),
    "no broken case is one a hook can meet": (
        build(fails=f"{{{BOTH.replace(')], env', '), ("B3", "true")], env')}}}"),
        {(EVERY_RULE, "")},
    ),
    "the check misses a rule": (
        build(CHECK.replace('"seen" in inputs', "False")),
        {(BREAK, "gone"), (BREAK, "binary")},
    ),
    "the check fails what is right": (
        build(CHECK.replace("not (asks and not output)", "not (asks and output)")),
        {(test, case) for test in (PASS, HOOK_PASS) for case in ("asks", UNSEEN)},
    ),
    "the check passes when its linter isn't there": (
        build(CHECK.replace('shutil.which("true")', '"true"')),
        {(BREAK, "bare"), (HOOK_BREAK, "bare")},
    ),
    "the check stops with an error when it is given no inputs, as in the hook": (
        build(CHECK.replace('if "seen" in inputs', 'if inputs["seen"]')),
        {(PASS, "asks"), (PASS, UNSEEN), (HOOK_PASS, "good"), (HOOK_PASS, "asks"), (HOOK_PASS, UNSEEN)}
        | {(test, case) for test in (BREAK, HOOK_BREAK) for case in ("bad", "bare")},
    ),
    "the check stops with an error on a file that isn't text": (
        build(CHECK.replace("(OSError, UnicodeDecodeError)", "OSError")),
        {(BREAK, "binary")},
    ),
    "the check doesn't run when it is called": (
        build(CHECK.partition("\nif __name__")[0]),
        {(test, case) for test in (PASS, HOOK_PASS) for case in ("good", "asks", UNSEEN)}
        | {(BREAK, case) for case in ("bad", "gone", "binary", "bare")}
        | {(HOOK_BREAK, case) for case in ("bad", "bare")},
    ),
}


def run(root: Path, files: dict[str, str]) -> set[tuple[str, str]]:
    """Write the skill's files and run its tests; gives each test that failed, with the case it failed on."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("test_check_word", root / "tests" / "test_check_word.py")
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, {"test_check_word": module}):
        spec.loader.exec_module(module)
        suite = unittest.defaultTestLoader.loadTestsFromModule(module)
        result = unittest.TextTestRunner(io.StringIO()).run(suite)
    failed = [test.id().rpartition(".")[2] for test, _ in [*result.failures, *result.errors]]
    return {(test, case.strip("[]")) for test, _, case in (each.partition(" ") for each in failed)}


class TestCheckTests(unittest.TestCase):
    """CheckTests runs a skill's cases on its check."""

    def test_check_tests_succeeds(self) -> None:
        """A right check with a case for every rule passes."""
        for name, files in PROVEN.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)

                # Act
                failed = run(root, files)

                # Assert
                self.assertEqual(failed, set())

    def test_check_tests_fails(self) -> None:
        """A wrong check, or a rule not proven, fails the tests that show it, and no other."""
        for name, (files, expected) in UNPROVEN.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)

                # Act
                failed = run(root, files)

                # Assert
                self.assertEqual(failed, expected)


if __name__ == "__main__":
    unittest.main()
