# Copyright 2026 Bold Minds
"""Run the unit tests of a skill's check: `python -m skill_check.testing <the check>`. The skill gives only the cases.

They are in `tests/check_<output>.json` in the skill's folder, named as the check is. It is this, with more cases:

    {
      "succeeds": {
        "a name": {"reply": "fix/late-bus"}
      },
      "fails": {
        "another type": {"reply": "bug/late-bus", "breaks": [["B2", "bug"]]}
      }
    }

Each case runs the check as its caller does, and all the check prints is held to what the case says. A case that gives
no inputs runs as the hook too, since a hook gives none; so does every passing one, without its inputs. Every skill is
tested on a reply that only says an input is missing, `only that <input> is missing`; a case of that name replaces it.

A file that most cases need is given once, in a `files` beside `succeeds` and `fails`. A case has it unless its own
`files` gives another, or null when it isn't there.

It prints and exits as unittest does, or with a line for each thing that is wrong with the file.
"""

import argparse
import contextlib
import io
import json
import os
import runpy
import sys
import tempfile
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar
from unittest import mock

from skill_check.check import Skill

if TYPE_CHECKING:
    from collections.abc import Container

AGAIN = "Reply again as `## Out` says, and with nothing else.\n"
MUST = {"succeeds": {"reply"}, "fails": {"reply", "breaks"}}  # what a case of each table must hold
MAY = {"inputs", "files", "env"}  # and what it may


@dataclass(frozen=True)
class Case:
    r"""A reply, and what stands around it. In every text, `<root>` is the folder the case's files are in.

    `inputs` are the inputs given. `files` are what each file holds, by its path in the folder: its text, or anything
    else but null, written as JSON. In a text, "\udcff" is a byte that isn't text, and one that starts with `#!` can be
    run, so it can stand in for a command. `breaks` are the rules the reply breaks, in the order the check finds them:
    each one's id, and where. `env` sets environment variables: `{"PATH": ""}` is a machine without the linter the
    check runs, and `{"PATH": "<root>/bin:/usr/bin:/bin"}` one where the case's own `bin/` comes first.
    """

    reply: str
    inputs: dict[str, str] = field(default_factory=dict)
    files: dict[str, object] = field(default_factory=dict)
    breaks: list[list[str]] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)


class CheckTests(unittest.TestCase):
    """The tests of a skill's check; `main` gives the skill, and its cases by their names."""

    skill: ClassVar[Skill]
    succeeds: ClassVar[dict[str, Case]]
    fails: ClassVar[dict[str, Case]]
    maxDiff = None

    @classmethod
    def setUpClass(cls) -> None:
        """Add what every skill is tested on, and find the broken replies that a hook can meet."""
        missing = {f"only that {name} is missing": Case(f"Missing: {name}: a value") for name in cls.skill.inputs}
        cls.passing = missing | cls.succeeds
        cls.hooked = {name: case for name, case in cls.fails.items() if not case.inputs}

    def unproven(self) -> list[str]:
        """Give what the cases leave unproven: each rule with no broken reply, replies that pass, the hook."""
        proven = {rule for case in self.fails.values() for rule, _ in case.breaks}
        gaps = {f"no case in `fails` breaks {rule}": rule in proven for rule in self.skill.rules}
        gaps["`succeeds` has no case"] = bool(self.succeeds)
        gaps["every case in `fails` gives inputs, so none can run as the hook"] = bool(self.hooked)
        return [gap for gap, is_proven in gaps.items() if not is_proven]

    def run_check(self, case: Case, root: Path, *, hook: bool = False) -> tuple[object, str, str]:
        """Write a case's files and run the check on its reply; gives the exit code and what each stream got."""
        for name, held in case.files.items():
            text = held if isinstance(held, str) else json.dumps(held, ensure_ascii=False)
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text.replace("<root>", str(root)), encoding="utf-8", errors="surrogateescape")
            (root / name).chmod(0o755 if text.startswith("#!") else 0o644)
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
        # Act
        gaps = self.unproven()

        # Assert
        self.assertEqual(gaps, [])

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
        for name, case in self.fails.items():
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


def once(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Read a JSON object, in which a second case of one name would take the first one's place unseen.

    Raises:
        ValueError: A name is given twice.

    """
    names = [name for name, _ in pairs]
    if twice := [name for name in names if names.count(name) > 1]:
        message = f"`{twice[0]}` is given twice"
        raise ValueError(message)
    return dict(pairs)


def wrong(tables: object, rules: Container[str]) -> list[str]:
    """Say each thing that would keep a case from being run as its writer meant it."""
    if not isinstance(tables, dict) or not all(isinstance(cases, dict) for cases in tables.values()):
        return ["must hold `succeeds` and `fails`, cases by their names, and may hold `files`, each of them an object"]
    found = [
        f"holds `{key}`, which isn't `files`, `succeeds` or `fails`" for key in tables if key not in {"files", *MUST}
    ]
    for where, name, case in ((table, *pair) for table in MUST for pair in tables.get(table, {}).items()):
        if not isinstance(case, dict) or not MUST[where] <= case.keys() <= MUST[where] | MAY:
            must, may = (", ".join(f"`{key}`" for key in sorted(keys)) for keys in (MUST[where], MAY))
            found.append(f"the case `{name}` in `{where}` must hold {must}, and may hold only {may} beside it")
            continue
        for broken in case.get("breaks", []):
            if not isinstance(broken, list) or [type(each) for each in broken] != [str, str]:
                found.append(
                    f"the case `{name}`: each of its `breaks` must be a list of two texts, a rule's id and where"
                )
            elif broken[0] not in rules:
                found.append(f"the case `{name}` breaks `{broken[0]}`, which isn't in rules.json")
    return found


def load(path: Path, rules: Container[str]) -> list[dict[str, Case]]:
    """Read a skill's cases, those in `succeeds`, then those in `fails`; exits with a line for each thing wrong."""
    try:
        tables = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=once)
    except OSError as error:
        sys.exit(f"{path}: can't be read: {error.strerror}")
    except ValueError as error:
        sys.exit(f"{path}: can't be read as JSON: {error}")
    if found := wrong(tables, rules):
        sys.exit("\n".join(f"{path}: {what}" for what in found))
    every = tables.get("files", {})
    return [{name: with_files(every, case) for name, case in tables.get(table, {}).items()} for table in MUST]


def with_files(every: dict[str, object], case: dict[str, Any]) -> Case:
    """Give a case with the files that every case has, less those it says aren't there."""
    files = every | case.get("files", {})
    return Case(**case | {"files": {path: held for path, held in files.items() if held is not None}})


def main(argv: list[str] | None = None) -> None:
    """Run the tests of the check named on the command line."""
    parser = argparse.ArgumentParser(description="Run the unit tests of a skill's check.")
    parser.add_argument("check", type=Path, help="the check, scripts/check_<output>.py in its skill's folder")
    script = parser.parse_args(argv).check.resolve()
    CheckTests.skill = Skill(script)
    CheckTests.succeeds, CheckTests.fails = load(
        script.parents[1] / "tests" / f"{script.stem}.json", CheckTests.skill.rules
    )
    unittest.main(__name__, argv=[__file__])


if __name__ == "__main__":
    main()
