# Copyright 2026 Bold Minds
"""Unit tests for scripts/blank.py, the part every written skill's check shares, with two rules filled in."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

import blank  # ruff: ignore[module-import-not-at-top-of-file]: needs the path set above

RULES = {
    "B1": {"id": "B1", "rule": "the reply is `good`", "fix": "reply `good`"},
    "B2": {"id": "B2", "rule": "`sources` is there", "fix": "name a file that is there"},
}
BAD = "B1 the reply: the reply is `good`. Fix: reply `good`"
GONE = "B2 gone.md: `sources` is there. Fix: name a file that is there"
AGAIN = "Reply again as `## Out` says, and with nothing else."
ASKS = "Q1: Which type? Pick: feat"


def broken(output: list[str], asks: list[str], inputs: dict[str, str]) -> list[tuple[str, object]]:
    """Stand in for a skill's own rules: the reply is `good`, unless it only asks, and the input `sources` is a file."""
    found: list[tuple[str, object]] = []
    if output != ["good"] and not (asks and not output):
        found.append(("B1", "the reply"))
    if "sources" in inputs and not Path(inputs["sources"]).is_file():
        found.append(("B2", inputs["sources"]))
    return found


# Each case: the reply, then the inputs given. blank.py sits in write-skill, so the inputs it takes are write-skill's.
PASSES = {
    "the output": ("good\n", []),
    "the output with a default it took": ("good\nTook: feat. Why: it is new.\n", []),
    "the output with a question": (f"good\n{ASKS}\n", []),
    "only a question": (f"{ASKS}\n", []),
    "only what is missing": ("Missing: task: a title\n", []),
    "an input given as none is as if it weren't given": ("good\n", ["sources="]),
}
# Each case: the reply, the inputs given, then the lines.
BREAKS = {
    "a wrong output": ("bad\n", [], [BAD]),
    "an empty reply": ("", [], [BAD]),
    "a question with no pick counts as output": ("Q1: Which type?\n", [], [BAD]),
    "a rule that needs an input": ("good\n", ["sources=gone.md"], [GONE]),
    "two rules at once, a line each": ("bad\n", ["sources=gone.md"], [BAD, GONE]),
}
USAGE = "give a reply file, then <input>=<value> for any of: sources, out\n"
# Each case: the command line.
MISTYPED = {
    "no reply file": [],
    "a reply file that isn't there": ["gone.md"],
    "an input the skill doesn't take": [__file__, "source=gone.md"],
    "an input with no =": [__file__, "sources"],
}

BROKEN = {"last_assistant_message": "bad"}
# Each case: the hook's input, then the exit code. Nothing is printed.
LETS_STOP = {
    "a reply that passes": ({"last_assistant_message": "good"}, 0),
    "a reply that only asks": ({"last_assistant_message": ASKS}, 0),
    "a broken reply it sent back once already": (BROKEN | {"stop_hook_active": True}, 0),
    "a broken reply while a subagent runs, keeping the hook": (
        BROKEN | {"background_tasks": [{"type": "subagent"}]},
        1,
    ),
    "a broken reply while its own check runs, keeping the hook": (
        BROKEN | {"background_tasks": [{"type": "shell", "command": "scripts/blank.py reply.md"}]},
        1,
    ),
}
# Each case: the hook's input. It prints the lines and exits 2.
SENDS_BACK = {
    "a broken reply": BROKEN,
    "a broken reply while some other command runs": BROKEN
    | {"background_tasks": [{"type": "shell", "command": "npm run dev"}]},
}


def run(argv: list[str], given: dict[str, Any] | None = None) -> tuple[int, str, str]:
    """Run main() with the stand-in rules; gives the exit code and what it printed on each stream."""
    out, err = io.StringIO(), io.StringIO()
    with (
        mock.patch.object(blank, "broken", broken),
        mock.patch.object(blank, "RULES", RULES),
        mock.patch.object(sys, "stdin", io.StringIO(json.dumps(given))),
        contextlib.redirect_stdout(out),
        contextlib.redirect_stderr(err),
    ):
        code = blank.main(argv)
    return code, out.getvalue(), err.getvalue()


class TestMain(unittest.TestCase):
    """main() checks a reply file, or the reply a Stop hook is given."""

    def test_main_succeeds(self) -> None:
        """A reply that breaks no rule prints the zero count."""
        for name, (reply, inputs) in PASSES.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                path = Path(folder) / "reply.md"
                path.write_text(reply, encoding="utf-8")

                # Act
                result = run([str(path), *inputs])

                # Assert
                self.assertEqual(result, (0, "FAILS: 0\n", ""))

    def test_main_fails(self) -> None:
        """Each broken rule prints its line, then the count."""
        for name, (reply, inputs, lines) in BREAKS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                path = Path(folder) / "reply.md"
                path.write_text(reply, encoding="utf-8")
                printed = "\n".join([*lines, f"FAILS: {len(lines)}", ""])

                # Act
                result = run([str(path), *inputs])

                # Assert
                self.assertEqual(result, (1, printed, ""))

    def test_main_fails_with_mistyped_arguments(self) -> None:
        """A command line it can't use says what to give, and checks nothing."""
        for name, argv in MISTYPED.items():
            with self.subTest(name):
                # Arrange
                given = None

                # Act
                result = run(argv, given)

                # Assert
                self.assertEqual(result, (1, USAGE, ""))

    def test_main_succeeds_with_hook(self) -> None:
        """A turn that may end prints nothing; the exit code says whether the hook stays."""
        for name, (given, code) in LETS_STOP.items():
            with self.subTest(name):
                # Arrange
                argv = ["--hook"]

                # Act
                result = run(argv, given)

                # Assert
                self.assertEqual(result, (code, "", ""))

    def test_main_fails_with_hook(self) -> None:
        """A broken reply is sent back: the lines and what to do, on both streams."""
        for name, given in SENDS_BACK.items():
            with self.subTest(name):
                # Arrange
                told = f"{BAD}\nFAILS: 1\n{AGAIN}\n"

                # Act
                result = run(["--hook"], given)

                # Assert
                self.assertEqual(result, (2, told, told))


if __name__ == "__main__":
    unittest.main()
