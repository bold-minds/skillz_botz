# Copyright 2026 Bold Minds
"""Unit tests for the skill's check: each case's reply and files in a fresh folder, then all main() prints."""

import contextlib
import importlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# In every text of a case, `<root>` is the folder the case's files are in, and "\udcff" a byte that isn't text.
# Each case: the reply, the inputs given, then each file's text by its path in the folder.
SUCCEEDS: dict[str, tuple[str, dict[str, str], dict[str, str]]] = {}
# Each case: the same, then every rule it breaks, in the order the check finds them: its id, and where.
FAILS: dict[str, tuple[str, dict[str, str], dict[str, str], list[tuple[str, str]]]] = {}
# The same, with no program on PATH: for a rule that the linter the check runs is there.
FAILS_BARE: dict[str, tuple[str, dict[str, str], dict[str, str], list[tuple[str, str]]]] = {}


# ---- The same in every skill's tests. ----

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
check = importlib.import_module(next(SCRIPTS.glob("check_*.py")).stem)

PASSES = SUCCEEDS | {f"only that {name} is missing": (f"Missing: {name}: a value", {}, {}) for name in check.INPUTS}
HOOKED = {name: case for name, case in FAILS.items() if not case[1]}  # a hook gives the check no inputs


def lay(folder: str, reply: str, inputs: dict[str, str], files: dict[str, str]) -> tuple[str, list[str]]:
    """Write a case's files and its reply; gives the reply, and the command line that checks it."""
    root = Path(folder) / "case"
    root.mkdir()
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text.replace("<root>", str(root)), encoding="utf-8", errors="surrogateescape")
    told = reply.replace("<root>", str(root))
    (Path(folder) / "reply.txt").write_text(told, encoding="utf-8")
    given = [f"{name}={value.replace('<root>', str(root))}" for name, value in inputs.items()]
    return told, [str(Path(folder) / "reply.txt"), *given]


def printed(folder: str, broken: list[tuple[str, str]]) -> str:
    """Write what the check prints for the rules a case breaks: a line each, then the count."""
    root = str(Path(folder) / "case")
    lines = [
        f"{rule} {where.replace('<root>', root)}: {check.RULES[rule]['rule']}. Fix: {check.RULES[rule]['fix']}\n"
        for rule, where in broken
    ]
    return "".join(lines) + f"FAILS: {len(lines)}\n"


def run(argv: list[str], reply: str = "") -> tuple[int, str, str]:
    """Run main(), a hook's JSON with the reply on stdin; gives the exit code and what it printed on each stream."""
    out, err = io.StringIO(), io.StringIO()
    with (
        mock.patch.object(sys, "stdin", io.StringIO(json.dumps({"last_assistant_message": reply}))),
        contextlib.redirect_stdout(out),
        contextlib.redirect_stderr(err),
    ):
        code = check.main(argv)
    return code, out.getvalue(), err.getvalue()


class TestMain(unittest.TestCase):
    """main() checks a reply file, or the reply a Stop hook is given."""

    maxDiff = None

    def test_cases_prove_every_rule(self) -> None:
        """The tables have replies that pass, some broken ones a hook can meet, and a broken one for every rule."""
        # Arrange
        rules = set(check.RULES)

        # Act
        proven = {rule for *_, broken in [*FAILS.values(), *FAILS_BARE.values()] for rule, _ in broken}

        # Assert
        self.assertEqual(proven, rules, "a rule of rules.json has no case in FAILS")
        self.assertTrue(SUCCEEDS, "SUCCEEDS has no case")
        self.assertTrue(HOOKED, "FAILS has no case without inputs, as in the hook")

    def test_main_succeeds(self) -> None:
        """A reply that breaks no rule prints the zero count."""
        for name, case in PASSES.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                _, argv = lay(folder, *case)

                # Act
                result = run(argv)

                # Assert
                self.assertEqual(result, (0, "FAILS: 0\n", ""))

    def test_main_fails(self) -> None:
        """Each broken rule prints its line, then the count."""
        for name, (*case, broken) in FAILS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                _, argv = lay(folder, *case)

                # Act
                result = run(argv)

                # Assert
                self.assertEqual(result, (1, printed(folder, broken), ""))

    @mock.patch.dict(os.environ, {"PATH": ""})
    def test_main_fails_with_no_linter(self) -> None:
        """A linter that isn't there is a broken rule, with its line, never a pass."""
        for name, (*case, broken) in FAILS_BARE.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                _, argv = lay(folder, *case)

                # Act
                result = run(argv)

                # Assert
                self.assertEqual(result, (1, printed(folder, broken), ""))

    def test_main_succeeds_with_hook(self) -> None:
        """A reply that breaks no rule lets the turn end, with no inputs to go by."""
        for name, case in PASSES.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                reply, _ = lay(folder, *case)

                # Act
                result = run(["--hook"], reply)

                # Assert
                self.assertEqual(result, (0, "", ""))

    def test_main_fails_with_hook(self) -> None:
        """A broken reply is sent back: the lines and what to do, on both streams."""
        for name, (*case, broken) in HOOKED.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                reply, _ = lay(folder, *case)
                told = f"{printed(folder, broken)}Reply again as `## Out` says, and with nothing else.\n"

                # Act
                result = run(["--hook"], reply)

                # Assert
                self.assertEqual(result, (2, told, told))


if __name__ == "__main__":
    unittest.main()
