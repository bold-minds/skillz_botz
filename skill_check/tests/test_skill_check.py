# Copyright 2026 Bold Minds
"""Unit tests for skill_check: a made-up skill's check with two rules, on a reply file and as a hook."""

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

RULES = [
    {"id": "B1", "rule": "the reply is `good`", "fix": "reply `good`"},
    {"id": "B2", "rule": "`seen` is there", "fix": "name a file that is there"},
]
BAD = "B1 the reply: the reply is `good`. Fix: reply `good`"
GONE = "B2 gone.md: `seen` is there. Fix: name a file that is there"
AGAIN = "Reply again as `## Out` says, and with nothing else."
ASKS = "Q1: Which type? Pick: feat"


def broken(output: list[str], asks: list[str], inputs: dict[str, str]) -> list[tuple[str, object]]:
    """Find what a made-up skill's reply breaks: it is `good`, unless it only asks, and the input `seen` is a file.

    On `crash` it gives a rule that rules.json doesn't hold.
    """
    found: list[tuple[str, object]] = [("B9", "the reply")] if output == ["crash"] else []
    if output != ["good"] and not (asks and not output):
        found.append(("B1", "the reply"))
    if "seen" in inputs and not Path(inputs["seen"]).is_file():
        found.append(("B2", inputs["seen"]))
    return found


# Each case: the reply, then the inputs given.
PASSES = {
    "the output": ("good\n", []),
    "the output with a default it took": ("good\nTook: feat. Why: it is new.\n", []),
    "the output with a question": (f"good\n{ASKS}\n", []),
    "only a question": (f"{ASKS}\n", []),
    "only what is missing": ("Missing: task: a title\n", []),
    "an input given as none is as if it weren't given": ("good\n", ["seen="]),
}
# Each case: the reply, the inputs given, then the lines.
BREAKS = {
    "a wrong output": ("bad\n", [], [BAD]),
    "an empty reply": ("", [], [BAD]),
    "a question with no pick counts as output": ("Q1: Which type?\n", [], [BAD]),
    "a rule that needs an input": ("good\n", ["seen=gone.md"], [GONE]),
    "two rules at once, a line each": ("bad\n", ["seen=gone.md"], [BAD, GONE]),
}
# Each case: the command line.
MISTYPED = {
    "no reply file": [],
    "a reply file that isn't there": ["gone.md"],
    "an input the skill doesn't take": [__file__, "saw=gone.md"],
    "an input with no =": [__file__, "seen"],
}

BROKEN = {"last_assistant_message": "bad"}
# Each case: the hook's input.
LETS_STOP = {
    "a reply that passes": {"last_assistant_message": "good"},
    "a reply that only asks": {"last_assistant_message": ASKS},
    "a broken reply it sent back once already": BROKEN | {"stop_hook_active": True},
}
STILL_RUNNING = {
    "a subagent": BROKEN | {"background_tasks": [{"type": "subagent"}]},
    "its own check": BROKEN | {"background_tasks": [{"type": "shell", "command": "scripts/check_word.py reply.md"}]},
}
# Each case: the hook's input, then the line it prints.
SENDS_BACK = {
    "a broken reply": (BROKEN, BAD),
    "a broken reply while some other command runs": (
        BROKEN | {"background_tasks": [{"type": "shell", "command": "npm run dev"}]},
        BAD,
    ),
    "a reply the skill's own rules crash on": (
        {"last_assistant_message": "crash"},
        "check_word.py stopped on this reply: KeyError('B9')",
    ),
}


def run(argv: list[str], given: dict[str, Any] | None = None) -> tuple[int, str, str]:
    """Run main() for the made-up skill; gives the exit code and what it printed on each stream."""
    out, err = io.StringIO(), io.StringIO()
    with (
        tempfile.TemporaryDirectory() as folder,
        mock.patch.object(sys, "argv", ["check_word.py", *argv]),
        mock.patch.object(sys, "stdin", io.StringIO(json.dumps(given))),
        contextlib.redirect_stdout(out),
        contextlib.redirect_stderr(err),
    ):
        (Path(folder) / "SKILL.md").write_text("---\nname: say-word\narguments: [task, seen]\n---\n", encoding="utf-8")
        (Path(folder) / "rules.json").write_text(json.dumps(RULES), encoding="utf-8")
        code = skill_check.main(f"{folder}/scripts/check_word.py", broken)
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
                usage = "give a reply file, then <input>=<value> for any of: task, seen\n"

                # Act
                result = run(argv)

                # Assert
                self.assertEqual(result, (1, usage, ""))

    def test_main_succeeds_with_hook(self) -> None:
        """A turn that may end prints nothing."""
        for name, given in LETS_STOP.items():
            with self.subTest(name):
                # Arrange
                argv = ["--hook"]

                # Act
                result = run(argv, given)

                # Assert
                self.assertEqual(result, (0, "", ""))

    def test_main_fails_with_work_still_running(self) -> None:
        """A turn that started work may end, and the exit code keeps the hook for the next one."""
        for name, given in STILL_RUNNING.items():
            with self.subTest(name):
                # Arrange
                argv = ["--hook"]

                # Act
                result = run(argv, given)

                # Assert
                self.assertEqual(result, (1, "", ""))

    def test_main_fails_with_hook(self) -> None:
        """A broken reply is sent back: the lines and what to do, on both streams."""
        for name, (given, line) in SENDS_BACK.items():
            with self.subTest(name):
                # Arrange
                told = f"{line}\nFAILS: 1\n{AGAIN}\n"

                # Act
                result = run(["--hook"], given)

                # Assert
                self.assertEqual(result, (2, told, told))


if __name__ == "__main__":
    unittest.main()
