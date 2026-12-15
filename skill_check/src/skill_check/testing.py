# Copyright 2026 Bold Minds
r"""Run the unit tests of a skill's check. The test file gives only its cases; the rest is here.

The test file, `tests/test_check_<output>.py` in the skill's folder, is this, with more cases:

    from typing import ClassVar

    from skill_check import testing
    from skill_check.testing import Case


    class TestCheck(testing.CheckTests):
        SUCCEEDS: ClassVar = {"a name": Case("fix/late-bus")}
        FAILS: ClassVar = {"another type": Case("bug/late-bus", breaks=[("B2", "bug")])}

Each case runs the check as its caller does, and all the check prints is held to what the case says. A case that gives
no inputs runs as the hook too, since a hook gives none; so does every passing one, without its inputs. Every skill is
tested on a reply that only says an input is missing, `only that <input> is missing`; a case of that name replaces it.
"""

import contextlib
import inspect
import io
import json
import os
import runpy
import sys
import tempfile
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar
from unittest import mock

from skill_check.check import Skill

AGAIN = "Reply again as `## Out` says, and with nothing else.\n"


@dataclass(frozen=True)
class Case:
    r"""A reply, and what stands around it. In every text, `<root>` is the folder the case's files are in.

    `inputs` are the inputs given. `files` are each file's text, by its path in the folder; in a file, "\udcff" is a
    byte that isn't text. `breaks` are the rules the reply breaks, in the order the check finds them: each one's id, and
    where. `env` sets environment variables: `{"PATH": ""}` is a machine where the linter the check runs isn't installed.
    """

    reply: str
    inputs: dict[str, str] = field(default_factory=dict)
    files: dict[str, str] = field(default_factory=dict)
    breaks: list[tuple[str, str]] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)


class CheckTests(unittest.TestCase):
    """The tests of a skill's check; a subclass in the skill's test file gives its cases, by their names."""

    SUCCEEDS: ClassVar[dict[str, Case]] = {}
    FAILS: ClassVar[dict[str, Case]] = {}
    maxDiff = None

    @classmethod
    def setUpClass(cls) -> None:
        """Find the check beside the test file, `scripts/check_<output>.py`, and what every skill is tested on."""
        tests = Path(inspect.getfile(cls)).resolve()
        cls.skill = Skill(tests.parents[1] / "scripts" / tests.name.removeprefix("test_"))
        missing = {f"only that {name} is missing": Case(f"Missing: {name}: a value") for name in cls.skill.inputs}
        cls.passing = missing | cls.SUCCEEDS
        cls.hooked = {name: case for name, case in cls.FAILS.items() if not case.inputs}

    def unproven(self) -> list[str]:
        """Give what the cases leave unproven: each rule with no broken reply, replies that pass, the hook."""
        proven = {rule for case in self.FAILS.values() for rule, _ in case.breaks}
        gaps = {f"no case in FAILS breaks {rule}": rule in proven for rule in self.skill.rules}
        gaps["SUCCEEDS has no case"] = bool(self.SUCCEEDS)
        gaps["every case in FAILS gives inputs, so none can run as the hook"] = bool(self.hooked)
        return [gap for gap, is_proven in gaps.items() if not is_proven]

    def run_check(self, case: Case, root: Path, *, hook: bool = False) -> tuple[object, str, str]:
        """Write a case's files and run the check on its reply; gives the exit code and what each stream got."""
        for name, text in case.files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text.replace("<root>", str(root)), encoding="utf-8", errors="surrogateescape")
        reply = case.reply.replace("<root>", str(root))
        out, err, code = io.StringIO(), io.StringIO(), None
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt") as file:
            file.write(reply)
            file.flush()
            given = [f"{name}={value.replace('<root>', str(root))}" for name, value in case.inputs.items()]
            argv = [str(self.skill.script), *(["--hook"] if hook else [file.name, *given])]
            with (
                mock.patch.object(sys, "argv", argv),
                mock.patch.object(sys, "path", [str(self.skill.script.parent), *sys.path]),
                mock.patch.object(sys, "stdin", io.StringIO(json.dumps({"last_assistant_message": reply}))),
                mock.patch.dict(os.environ, {key: text.replace("<root>", str(root)) for key, text in case.env.items()}),
                contextlib.redirect_stdout(out),
                contextlib.redirect_stderr(err),
            ):
                try:
                    runpy.run_path(argv[0], run_name="__main__")
                except SystemExit as end:
                    code = end.code
        return code, out.getvalue(), err.getvalue()

    def printed(self, case: Case, root: Path) -> str:
        """Write what the check prints for the rules a case breaks: a line each, then the count."""
        lines = [self.skill.line(rule, where.replace("<root>", str(root))) for rule, where in case.breaks]
        return "".join(f"{line}\n" for line in lines) + f"FAILS: {len(lines)}\n"

    def test_unproven_succeeds(self) -> None:
        """The cases leave nothing unproven."""
        # Arrange
        nothing: list[str] = []

        # Act
        gaps = self.unproven()

        # Assert
        self.assertEqual(gaps, nothing)

    def test_check_succeeds(self) -> None:
        """A reply that breaks no rule prints the zero count."""
        for name, case in self.passing.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()

                # Act
                result = self.run_check(case, root)

                # Assert
                self.assertEqual(result, (0, "FAILS: 0\n", ""))

    def test_check_fails(self) -> None:
        """Each broken rule prints its line, then the count."""
        for name, case in self.FAILS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()

                # Act
                result = self.run_check(case, root)

                # Assert
                self.assertEqual(result, (1, self.printed(case, root), ""))

    def test_check_succeeds_with_hook(self) -> None:
        """A reply that breaks no rule lets the turn end, with no inputs to go by."""
        for name, case in self.passing.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()

                # Act
                result = self.run_check(case, root, hook=True)

                # Assert
                self.assertEqual(result, (0, "", ""))

    def test_check_fails_with_hook(self) -> None:
        """A broken reply is sent back: the lines and what to do, on both streams."""
        for name, case in self.hooked.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()
                told = self.printed(case, root) + AGAIN

                # Act
                result = self.run_check(case, root, hook=True)

                # Assert
                self.assertEqual(result, (2, told, told))
