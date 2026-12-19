# Copyright 2026 Bold Minds
"""Unit tests for scripts/check_sort.py: each case of check_sort_cases.json, then all main() prints and writes.

check_sort.py checks a written skill, so every case has one: the made-up skill in check_sort_files/SKILL.md, which
breaks no rule. A case says what is different in its own by `edits`, each `[<file>, <old>, <new>]`. In the rulings,
`<root>` stands for the case's folder.

What is at the top of the JSON breaks no rule either, and is what a case has unless it says otherwise: the rows, their
rulings, the settings beside them, the skill's rules, and what a check that passes prints and leaves in dropped.md. A
case may also name other `files`, the check's `mode` when it isn't 755, and what is `gone`.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from rule_line import SKILL, line

from tools.tests.case_folder import each, put, run, there

sys.path.insert(0, str(SKILL / "scripts"))

import check_sort

CASES = json.loads(Path(__file__).with_name("check_sort_cases.json").read_text(encoding="utf-8"))
FOLDER = "made/skills/name-branch"
MADE_UP = (Path(__file__).parent / "check_sort_files" / "SKILL.md").read_text(encoding="utf-8")
# a check, as far as check_sort.py reads one; it names the library's version, which changes, so it isn't in the JSON
LIBRARY = json.loads((SKILL / "library.json").read_text(encoding="utf-8"))["skill_check"]
CHECK = f"""#!/usr/bin/env -S uv run --script
# /// script
# dependencies = ["{LIBRARY}"]
# ///
sys.exit(skill_check.main(__file__, broken))
"""


def arrange(root: Path, case: dict[str, Any]) -> dict[str, str]:
    """Write a case's files; gives all there are."""
    has = CASES | case
    rulings = json.dumps(has["rulings"] | {"settings": has["settings"]}).replace("<root>", str(root))
    files = {
        "sources/sentences.json": has["rows"],
        "sources/rulings.json": json.loads(rulings),  # a full path in a ruling starts at <root>, the case's folder
        f"{FOLDER}/rules.json": has["rules"],
        f"{FOLDER}/SKILL.md": MADE_UP,
        f"{FOLDER}/scripts/check_branch.py": CHECK,
    } | case.get("files", {})
    for file, old, new in case.get("edits", []):
        before, after = files[f"{FOLDER}/{file}"].split(old)  # stops unless the old text is there once
        files[f"{FOLDER}/{file}"] = before + new + after
    put(root, files)
    (root / FOLDER / "scripts" / "check_branch.py").chmod(int(case.get("mode", "755"), 8))
    for name in case.get("gone", []):
        (root / name).unlink()
    return there(root)


class TestMain(unittest.TestCase):
    """main() prints a line per broken rule, or the dropped rows' count and the questions, then the count."""

    maxDiff = None

    def test_main_succeeds(self) -> None:
        """With no rule broken, dropped.md lists the dropped rows, and their count and the questions print."""
        for name, command, case in each(CASES["passes"]):
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                files = arrange(Path(folder), case)
                expected = CASES | case

                # Act
                result = run(check_sort.main, Path(folder), command)

                # Assert
                after = files | {"sources/dropped.md": expected["dropped.md"]}
                self.assertEqual((result, there(Path(folder))), ((0, expected["prints"]), after))

    def test_main_fails(self) -> None:
        """A broken rule prints its id, where it broke, what it says and its fix, then the count; nothing is written."""
        for name, command, case in each(CASES["breaks"]):
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                files = arrange(Path(folder), case)

                # Act
                result = run(check_sort.main, Path(folder), command)

                # Assert
                prints = case.get("prints") or f"{line(case['broken'])}FAILS: 1\n"
                self.assertEqual((result, there(Path(folder))), ((1, prints), files))

    def test_main_fails_with_a_file_it_cant_read(self) -> None:
        """A file that can't be read prints its line and no count, since what else is broken isn't known."""
        for name, command, case in each(CASES["unread"]):
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                files = arrange(Path(folder), case)

                # Act
                result = run(check_sort.main, Path(folder), command)

                # Assert
                self.assertEqual((result, there(Path(folder))), ((1, line(case["broken"])), files))


if __name__ == "__main__":
    unittest.main()
