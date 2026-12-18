# Copyright 2026 Bold Minds
"""Unit tests for skill_check: a made-up skill's check, run on each reply and hook input in skill_check_cases.json."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import skill_check

CASES = json.loads(Path(__file__).with_name("skill_check_cases.json").read_text(encoding="utf-8"))


def broken(output: list[str], asks: list[str], inputs: dict[str, str]) -> list[tuple[str, object]]:
    """Find the rules a made-up skill's reply breaks: it must be `good` unless it only asks, and `seen` must be a file.

    On `crash` it returns a rule that isn't in rules.json.
    """
    found: list[tuple[str, object]] = [("B9", "the reply")] if output == ["crash"] else []
    if output != ["good"] and not (asks and not output):
        found.append(("B1", "the reply"))
    if "seen" in inputs and not Path(inputs["seen"]).is_file():
        found.append(("B2", inputs["seen"]))
    return found


def run(argv: list[str], given: dict[str, Any] | None = None, reply: str = "") -> tuple[int, str, str]:
    """Run main() for the made-up skill, whose folder is `<root>` and whose reply is in reply.md.

    Return the exit code and what it printed on each stream.
    """
    out, err = io.StringIO(), io.StringIO()
    with tempfile.TemporaryDirectory() as root:
        (Path(root) / "SKILL.md").write_text(CASES["skill"]["SKILL.md"], encoding="utf-8")
        (Path(root) / "rules.json").write_text(json.dumps(CASES["skill"]["rules.json"]), encoding="utf-8")
        (Path(root) / "reply.md").write_text(reply, encoding="utf-8")
        with (
            mock.patch.object(sys, "argv", ["check_word.py", *(each.replace("<root>", root) for each in argv)]),
            mock.patch.object(sys, "stdin", io.StringIO(json.dumps(given))),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = skill_check.main(f"{root}/scripts/check_word.py", broken)
    return code, out.getvalue(), err.getvalue()


class TestMain(unittest.TestCase):
    """main() checks a reply file, or the reply a Stop hook receives."""

    def test_main_succeeds(self) -> None:
        """A reply that breaks no rule prints a count of zero."""
        for name, case in CASES["passes"].items():
            with self.subTest(name):
                # Arrange
                argv = ["<root>/reply.md", *case["inputs"]]

                # Act
                result = run(argv, reply=case["reply"])

                # Assert
                self.assertEqual(result, (0, "FAILS: 0\n", ""))

    def test_main_fails(self) -> None:
        """Each broken rule prints its line, then the count."""
        for name, case in CASES["breaks"].items():
            with self.subTest(name):
                # Arrange
                argv = ["<root>/reply.md", *case["inputs"]]

                # Act
                result = run(argv, reply=case["reply"])

                # Assert
                self.assertEqual(result, (1, case["prints"], ""))

    def test_main_fails_with_mistyped_arguments(self) -> None:
        """A command line it can't use prints what to give, and nothing is checked."""
        for name, argv in CASES["mistyped"].items():
            with self.subTest(name):
                # Arrange
                usage = "give a reply file, then <input>=<value> for any of: task, seen\n"

                # Act
                result = run(argv)

                # Assert
                self.assertEqual(result, (1, usage, ""))

    def test_main_succeeds_with_hook(self) -> None:
        """When the turn is allowed to end, nothing is printed."""
        for name, given in CASES["lets stop"].items():
            with self.subTest(name):
                # Arrange
                argv = ["--hook"]

                # Act
                result = run(argv, given)

                # Assert
                self.assertEqual(result, (0, "", ""))

    def test_main_fails_with_work_still_running(self) -> None:
        """A turn whose work is still running may end, and the exit code keeps the hook in place for the next turn."""
        for name, given in CASES["still running"].items():
            with self.subTest(name):
                # Arrange
                argv = ["--hook"]

                # Act
                result = run(argv, given)

                # Assert
                self.assertEqual(result, (1, "", ""))

    def test_main_fails_with_hook(self) -> None:
        """A broken reply is sent back with its lines and what to do, on both stdout and stderr."""
        for name, case in CASES["sends back"].items():
            with self.subTest(name):
                # Arrange
                argv = ["--hook"]

                # Act
                result = run(argv, case["given"])

                # Assert
                self.assertEqual(result, (2, case["prints"], case["prints"]))


if __name__ == "__main__":
    unittest.main()
