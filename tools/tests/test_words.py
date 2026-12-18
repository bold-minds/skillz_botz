# Copyright 2026 Bold Minds
"""Unit tests for tools/words.py: each case in words_cases.json runs in a fresh folder that contains a menu.

A file's contents, or what is printed, is given as text exactly as it is; any other value is written as JSON, the way
`words` writes it.
"""

import errno
import fcntl
import json
import os
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path
from typing import Any
from unittest import mock

from tools import words
from tools.tests import case_folder
from tools.tests.case_folder import put, text, there

CASES = json.loads(Path(__file__).with_name("words_cases.json").read_text(encoding="utf-8"))
MENU, VERSION = CASES["menu"], CASES["version"]
NOON = datetime.fromisoformat("2027-01-05T12:00:00.000005-07:00")  # the time every command here runs at
APPROVE = "approve words.json --step write-menu --where chat --words go.txt --shown"


def run(root: Path, command: str, within: str = ".") -> tuple[int, str]:
    """Run main() at noon in the folder, or one inside it; return the exit code and what it printed, minus the root."""
    with mock.patch.object(words, "datetime") as now:
        now.now.return_value.astimezone.return_value = NOON
        code, printed = case_folder.run(words.main, root.resolve(), command, within)
    return code, printed.replace("<root>/", "")


class TestMain(unittest.TestCase):
    """main() prints the command's result and saves it, or prints one line saying why not and changes no file."""

    def setUp(self) -> None:
        """Make the first folder, for a test with one case."""
        self.fresh()

    def fresh(self, *files: dict[str, Any]) -> None:
        """Make a fresh folder that contains the menu and these files."""
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for each in (MENU, *files):
            put(self.root, each)

    def approve_then(self, case: dict[str, Any]) -> None:
        """Approve the paths with the command itself, then make the changes the case says happened since."""
        self.fresh(case.get("before", {}), {"go.txt": "go"})
        paths = case.get("approved", "menu")
        _, shown = run(self.root, f"version words.json {paths}")
        self.assertEqual(run(self.root, f"{APPROVE} {shown.strip()} {paths}"), (0, "Approved: W1\n"))
        put(self.root, case.get("since", {}))
        for name in case.get("gone", []):
            (self.root / name).unlink()

    def test_main_succeeds_with_add(self) -> None:
        """Each entry is saved once, exactly as given, and its id is printed."""
        for name, case in CASES["add"].items():
            with self.subTest(name):
                # Arrange
                self.fresh(case["files"], {"a.json": case["entries"]})

                # Act
                result = run(self.root, "add words.json a.json")

                # Assert
                after = MENU | {"a.json": text(case["entries"]), "words.json": text(case["keeps"])}
                self.assertEqual((result, there(self.root)), ((0, case["prints"]), after))

    def test_main_succeeds_with_add_while_another_writes(self) -> None:
        """A command waits for the one before it, so what both of them add is saved."""
        # Arrange
        case = CASES["add"]["a person took W1 out"]
        put(self.root, {"a.json": case["entries"]})
        results = []
        second = threading.Thread(target=lambda: results.append(run(self.root, "add words.json a.json")))
        first = os.open(self.root, os.O_RDONLY)
        fcntl.flock(first, fcntl.LOCK_SH)  # only a command that needs an exclusive lock waits for this

        # Act
        second.start()
        second.join(0.1)  # enough time for it to go wrong if it didn't wait
        put(self.root, case["files"])
        os.close(first)
        second.join()

        # Assert
        self.assertEqual((results, there(self.root)["words.json"]), ([(0, case["prints"])], text(case["keeps"])))

    def test_main_succeeds_with_version(self) -> None:
        """The version is the same no matter how the paths are written."""
        (self.root / "here").symlink_to(".")
        for name, case in CASES["written"].items():
            with self.subTest(name):
                # Act
                result = run(self.root, case["run"], case["in"])

                # Assert
                self.assertEqual((result, there(self.root)), ((0, f"{VERSION}\n"), MENU))

    def test_main_succeeds_with_approve(self) -> None:
        """The approval is saved with its exact words and each file's hash."""
        # Arrange
        kept = CASES["add"]["its words come back exactly"]["keeps"]
        files = {"go.txt": kept[0]["words"], "words.json": kept}
        put(self.root, files)

        # Act
        result = run(self.root, f"{APPROVE} {VERSION} <root>/menu")

        # Assert
        after = there(self.root)
        hashes = json.loads(after.pop("words.json.versions/W2.json"))
        approval = {"step": "write-menu", "kind": "approval", "about": "menu", "version": VERSION}
        approved = MENU | files | {"words.json": text([*kept, kept[0] | {"id": "W2"} | approval])}
        self.assertEqual((result, after, hashes), ((0, "Approved: W2\n"), approved, CASES["hashes"]))

    def test_main_succeeds_with_approved(self) -> None:
        """An approval stands while nothing it covers has changed."""
        for name, case in CASES["stands"].items():
            with self.subTest(name):
                # Arrange
                self.approve_then(case)

                # Act
                result = run(self.root, f"approved words.json --step write-menu {case.get('asked', 'menu')}")

                # Assert
                self.assertEqual(result, (0, "Approved: W1\n"))

    def test_main_succeeds_with_notes(self) -> None:
        """The notes are the entries exactly as they were saved."""
        files = {"words.json": text(CASES["notes"]["words.json"])}
        put(self.root, files)
        for name, case in CASES["notes"]["cases"].items():
            with self.subTest(name):
                # Act
                result = run(self.root, case["run"])

                # Assert
                self.assertEqual((result, there(self.root)), ((0, text(case["prints"])), MENU | files))

    def test_main_fails(self) -> None:
        """One line says what is wrong, and every file is left unchanged."""
        for name, case in CASES["refused"].items():
            with self.subTest(name):
                # Arrange
                self.fresh(case["files"])
                before = there(self.root)

                # Act
                result = run(self.root, case["run"])

                # Assert
                self.assertEqual((result, there(self.root)), ((1, f"{case['prints']}\n"), before))

    def test_main_fails_with_approved(self) -> None:
        """An approval lapses once anything it covers has changed, and the line says what changed."""
        for name, case in CASES["lapses"].items():
            with self.subTest(name):
                # Arrange
                self.approve_then(case)

                # Act
                result = run(self.root, f"approved words.json --step write-menu {case.get('asked', 'menu')}")

                # Assert
                self.assertEqual(result, (1, f"Not approved: changed since W1: {case['changed']}\n"))

    def test_main_fails_with_approved_through_links(self) -> None:
        """A link in the folder covers what it points to, a file or a folder, but not the folder the link is in."""
        # Arrange
        put(self.root, {"kitchen/tea.txt": "Hot", "go.txt": "go"})
        links = {"menu/all": "../kitchen", "menu/tea": "../kitchen/tea.txt", "menu/up": "..", "kitchen/again": "."}
        for link, to in links.items():
            (self.root / link).symlink_to(to)
        _, shown = run(self.root, "version words.json menu")
        run(self.root, f"{APPROVE} {shown.strip()} menu")
        put(self.root, {"kitchen/tea.txt": "Cold"})

        # Act
        result = run(self.root, "approved words.json --step write-menu menu")

        # Assert
        self.assertEqual(result, (1, "Not approved: changed since W1: menu/all/tea.txt, menu/tea\n"))

    def test_main_fails_with_a_full_disk(self) -> None:
        """words.json is left unchanged when the new one can't replace it."""
        # Arrange
        case = CASES["add"]["a person took W1 out"]
        put(self.root, case["files"] | {"a.json": case["entries"]})
        before = there(self.root)

        # Act
        with mock.patch.object(Path, "replace", side_effect=OSError(errno.ENOSPC, "No space left on device")):
            result = run(self.root, "add words.json a.json")

        # Assert
        after = before | {".words.json.part": text(case["keeps"])}
        self.assertEqual((result, there(self.root)), ((1, "words: words.json: No space left on device\n"), after))


if __name__ == "__main__":
    unittest.main()
