# Copyright 2026 Bold Minds
"""Unit tests for tools/words.py: each case's files in a fresh folder, then what main() prints and every file there."""

import contextlib
import errno
import fcntl
import hashlib
import io
import json
import os
import tempfile
import threading
import unittest
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from unittest import mock

from tools import words

NOON = "2027-01-05T12:00:00-07:00"  # when every command here runs
SIX = ("where", "step", "kind", "about", "version", "words")
EXACT = 'It\'s "hot" ☕😀\r\n\tno \\n, <b>yes</b>\n\n'  # all that could come back changed


def entry(*given: str) -> dict[str, str]:
    """Build an entry to add, from its six values in order."""
    return dict(zip(SIX, given, strict=True))


def kept(*entries: dict[str, str], first: int = 1) -> str:
    """Build words.json, its entries W1, W2 and on, all kept at noon."""
    listed = [{"id": f"W{number}", "at": NOON} | each for number, each in enumerate(entries, first)]
    return json.dumps(listed, indent=2, ensure_ascii=False) + "\n"


def sha(text: str) -> str:
    """Hash a text, as a file that holds it is hashed."""
    return hashlib.sha256(text.encode()).hexdigest()


WANT = entry("chat", "start", "said", "", "", "A menu for the café")
GREY = entry("menu page", "write-menu", "comment", "Soup", "3f9a", "make it grey")
WEEKLY = entry("menu page", "write-menu", "answer", "Can it change? Pick: No", "3f9a", "Disagree: weekly")
OTHER = entry("chat", "design-app", "comment", "", "", "nicer")

# the menu, what a version of its folder is made of, and an approval of it
MENU = {"menu/menu.json": '{"soup": 4}', "menu/dishes/soup.txt": "Hot\r\n"}
HASHES = {"menu": ""} | {name: sha(text) for name, text in MENU.items()}
VERSION = sha(json.dumps(HASHES, sort_keys=True))
GO = entry("chat", "write-menu", "approval", "menu", VERSION, EXACT)

# what make-page and make-whiteboard write
PAGE = f'\n<!doctype html>\n<head><title>Menu</title>\n<meta name="made-from" content="{VERSION}">\n</head>'
BOARD = json.dumps({"made-from": VERSION, "title": "The menu", "ops": []}, indent=2)
ASKS = '{"title": "The menu", "questions": []}'  # what a skill leaves when it asks

ADD = ["add", "words.json", "a.json"]
APPROVE = ["approve", "words.json", "--step", "write-menu", "--where", "chat", "--words", "go.txt", "--shown"]
ASK = ["approved", "words.json", "--step", "write-menu"]
NOTE = ["notes", "words.json", "--step", "write-menu"]

# Each case: the files before, the entries added, the ids printed, and all that words.json then holds.
ADDED = {
    "the first, with no words.json": ({}, [WANT, GREY], "W1\nW2\n", kept(WANT, GREY)),
    "one more": ({"words.json": kept(WANT)}, [GREY], "W2\n", kept(WANT, GREY)),
    "the same again, and the file isn't written": (
        {"words.json": kept(WANT, GREY) + "\n"},
        [GREY, WANT],
        "W2\nW1\n",
        kept(WANT, GREY) + "\n",
    ),
    "the same twice in one file": ({}, [GREY, GREY], "W1\nW1\n", kept(GREY)),
    "each differs in one of the six": (
        {"words.json": kept(GREY)},
        [GREY | {key: "answer"} for key in SIX],
        "W2\nW3\nW4\nW5\nW6\nW7\n",
        kept(GREY, *(GREY | {key: "answer"} for key in SIX)),
    ),
    "an answer changed, then changed back": (
        {"words.json": kept(WEEKLY, WEEKLY | {"words": "Agree"})},
        [WEEKLY, WEEKLY],
        "W3\nW3\n",
        kept(WEEKLY, WEEKLY | {"words": "Agree"}, WEEKLY),
    ),
    "an earlier comment again": (
        {"words.json": kept(GREY, GREY | {"words": "and bigger"})},
        [GREY],
        "W1\n",
        kept(GREY, GREY | {"words": "and bigger"}),
    ),
    "its words come back exactly": ({}, [GREY | {"words": EXACT}], "W1\n", kept(GREY | {"words": EXACT})),
    "its keys in another order": ({}, [dict(reversed(GREY.items()))], "W1\n", kept(GREY)),
    "a person took W1 out": (
        {"words.json": kept(WANT, OTHER, first=2)},
        [GREY],
        "W4\n",
        kept(WANT, OTHER, GREY, first=2),
    ),
}

# Each case: the folder the command runs in, and words.json and the paths as written there; <root> is the case's folder.
WRITTEN = {
    "from its folder": (".", "words.json", ["menu"]),
    "with a slash": (".", "words.json", ["menu/"]),
    "twice": (".", "words.json", ["menu", "menu"]),
    "in full": ("menu", "<root>/words.json", ["<root>/menu"]),
    "from another folder": ("menu/dishes", "../../words.json", [".."]),
    "through a link": (".", "here/words.json", ["here/menu"]),
}


@dataclass
class Since:
    """What happened after the menu was approved: the files written and gone since, and the paths asked about."""

    files: dict[str, str] = field(default_factory=dict)
    gone: list[str] = field(default_factory=list)
    covers: list[str] = field(default_factory=lambda: ["menu"])  # the paths approved
    asked: list[str] = field(default_factory=lambda: ["menu"])
    before: dict[str, str] = field(default_factory=dict)  # beside MENU, when it was approved


STANDS = {
    "nothing": Since(),
    "its page is made": Since({"menu/menu.html": PAGE}),
    "its page is made again": Since({"menu/menu.html": f"{PAGE}<p>New"}, before={"menu/menu.html": PAGE}),
    "its whiteboard is made": Since({"menu/board.json": BOARD}),
    "a question is open": Since({"menu/open-menu.json": ASKS}),
    "a question is settled": Since(gone=["menu/open-menu.json"], before={"menu/open-menu.json": ASKS}),
    "a hidden file and folder": Since({"menu/.draft": "a", "menu/.git/config": "b"}),
    "a file beside it": Since({"other.txt": "a"}),
    "the paths in another order": Since(covers=["menu/menu.json", "menu"], asked=["menu", "menu/menu.json"]),
    "the folder that holds words.json": Since(covers=["."], asked=["."]),
}

# Each case, and the names of what changed.
LAPSES = {
    "a file named as open questions are": (Since({"menu/open-hours.json": '{"mon": 9}'}), "menu/open-hours.json"),
    "a page of open questions' name": (Since({"menu/open-menu.html": '"questions"'}), "menu/open-menu.html"),
    "another file named words.json": (Since({"menu/words.json": "[]"}), "menu/words.json"),
    "a template for a page": (Since({"menu/page.html": PAGE.replace(VERSION, "{{ stamp }}")}), "menu/page.html"),
    "a file is changed": (Since({"menu/menu.json": "{}"}), "menu/menu.json"),
    "a file is changed, and the paths are in another order": (
        Since({"menu/menu.json": "{}"}, covers=["menu/menu.json", "menu"], asked=["menu", "menu/menu.json"]),
        "menu/menu.json",
    ),
    "only a line's ending is changed": (Since({"menu/dishes/soup.txt": "Hot\n"}), "menu/dishes/soup.txt"),
    "a file is added": (Since({"menu/tea.txt": "Hot"}), "menu/tea.txt"),
    "a file is renamed": (
        Since({"menu/dishes/tea.txt": "Hot\r\n"}, gone=["menu/dishes/soup.txt"]),
        "menu/dishes/soup.txt, menu/dishes/tea.txt",
    ),
    "the one file approved is gone": (
        Since(gone=["menu/menu.json"], covers=["menu/menu.json"], asked=["menu/menu.json"]),
        "menu/menu.json",
    ),
    "a hidden file that was named": (
        Since({"menu/.draft": "b"}, before={"menu/.draft": "a"}, covers=["menu/.draft"], asked=["menu/.draft"]),
        "menu/.draft",
    ),
    "a file that quotes a page": (
        Since({"menu/how.md": f"Two\n{PAGE}"}, before={"menu/how.md": f"One\n{PAGE}"}),
        "menu/how.md",
    ),
    "a file that isn't text": (
        Since({"menu/a.png": "\udcff\udcfe"}, before={"menu/a.png": "\udcff\udcff"}),
        "menu/a.png",
    ),
    "a file whose name isn't UTF-8": (Since({"menu/\udcff": "a"}), "menu/\\udcff"),
}

# Each case: words.json, what is asked beside the step, and the notes of write-menu.
NOTED = {
    "the step's comments and answers": (
        kept(WANT, GREY | {"words": EXACT}, OTHER, GO, WEEKLY, WEEKLY | {"kind": "said"}),
        [],
        [("W2", GREY | {"words": EXACT}), ("W5", WEEKLY)],
    ),
    "after one of them": (kept(GREY, WEEKLY), ["--since", "W1"], [("W2", WEEKLY)]),
    "after another step's": (kept(GREY, OTHER, WEEKLY), ["--since", "W2"], [("W3", WEEKLY)]),
    "after the last": (kept(GREY), ["--since", "W1"], []),
    "none yet": (kept(WANT), [], []),
}

MUST = f"must hold {', '.join(SIX)}, each a text, and nothing else"
MUST_KEPT = f"must hold id, at, {', '.join(SIX)}, each a text, and nothing else"
NOTHING = "nothing there that an approval can cover"
HASHES_FILE = "words.json.versions/W1.json"

# Each case: the files, the command, and the line it prints.
REFUSED = {
    "the entries aren't JSON": (
        {"a.json": "[1\n"},
        ADD,
        "words: a.json: Expecting ',' delimiter: line 2 column 1 (char 3)",
    ),
    "the entries aren't a list": ({"a.json": json.dumps(GREY)}, ADD, "words: a.json: isn't a JSON list"),
    "the entries aren't there": ({}, ADD, "words: a.json: No such file or directory"),
    "an entry isn't an object": ({"a.json": "[1]"}, ADD, f"words: a.json: entry 1 {MUST}"),
    "the second entry lacks a key": (
        {"a.json": json.dumps([GREY, {"words": "hi"}]), "words.json": kept(WANT)},
        ADD,
        f"words: a.json: entry 2 {MUST}",
    ),
    "an entry has a key more": (
        {"a.json": json.dumps([GREY | {"notes": "hi"}])},
        ADD,
        f"words: a.json: entry 1 {MUST}",
    ),
    "an entry holds what isn't text": (
        {"a.json": json.dumps([GREY | {"words": 3}])},
        ADD,
        f"words: a.json: entry 1 {MUST}",
    ),
    "an approval is added": (
        {"a.json": json.dumps([GO])},
        ADD,
        "words: a.json: entry 1: the kind 'approval' isn't one of said, comment, answer",
    ),
    "words.json's folder isn't there": (
        {"a.json": json.dumps([GREY])},
        ["add", "no/words.json", "a.json"],
        "words: no: No such file or directory",
    ),
    "add: words.json is cut short": (
        {"a.json": json.dumps([GREY]), "words.json": "["},
        ADD,
        "words: words.json: Expecting value: line 1 column 2 (char 1)",
    ),
    "approved: words.json is empty": (
        {"words.json": ""},
        [*ASK, "menu"],
        "words: words.json: Expecting value: line 1 column 1 (char 0)",
    ),
    "notes: words.json lost an id": (
        {"words.json": json.dumps([GREY])},
        NOTE,
        f"words: words.json: entry 1 {MUST_KEPT}",
    ),
    "notes: words.json has a kind misspelt": (
        {"words.json": kept(GREY | {"kind": "coment"})},
        NOTE,
        "words: words.json: entry 1: the kind 'coment' isn't one of said, comment, answer, approval",
    ),
    "notes: words.json isn't there": ({}, NOTE, "words: words.json: No such file or directory"),
    "notes: since an entry that isn't there": (
        {"words.json": kept(GREY)},
        [*NOTE, "--since", "W2"],
        "words: words.json: has no entry W2",
    ),
    "version: one of the paths isn't there": (MENU, ["version", "words.json", "menu", "tea"], f"words: tea: {NOTHING}"),
    "version: a page": ({"a.html": PAGE}, ["version", "words.json", "a.html"], f"words: a.html: {NOTHING}"),
    "version: words.json": (
        {"words.json": kept(GREY)},
        ["version", "words.json", "words.json"],
        f"words: words.json: {NOTHING}",
    ),
    "approve: changed since shown": (MENU | {"go.txt": "go"}, [*APPROVE, sha(""), "menu"], "Changed since shown"),
    "approve: gone since shown": ({"go.txt": "go"}, [*APPROVE, VERSION, "menu"], "Changed since shown"),
    "approve: the words aren't UTF-8": (
        MENU | {"go.txt": "\udcff"},
        [*APPROVE, VERSION, "menu"],
        "words: go.txt: 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte",
    ),
    "approve: the hashes can't be kept": (
        MENU | {"go.txt": "go", "words.json.versions": ""},
        [*APPROVE, VERSION, "menu"],
        "words: words.json.versions: File exists",
    ),
    "approved: no words.json": (MENU, [*ASK, "menu"], "Not approved: never"),
    "approved: only another step is": (
        MENU | {"words.json": kept(GO | {"step": "start"}, GREY)},
        [*ASK, "menu"],
        "Not approved: never",
    ),
    "approved: an earlier version was, and the last isn't it": (
        MENU
        | {"words.json": kept(GO | {"version": ""}, GO, GO | {"version": ""}), "words.json.versions/W3.json": "{}"},
        [*ASK, "menu"],
        "Not approved: changed since W3: menu, menu/dishes/soup.txt, menu/menu.json",
    ),
    "approved: other paths were": (
        MENU | {"words.json": kept(GO | {"about": "menu tea.txt"})},
        [*ASK, "menu/menu.json"],
        "Not approved: W1 is of menu tea.txt",
    ),
    "approved: the hashes are gone": (
        {"words.json": kept(GO)},
        [*ASK, "menu"],
        f"words: {HASHES_FILE}: No such file or directory",
    ),
    "approved: the hashes aren't an object": (
        {"words.json": kept(GO), HASHES_FILE: "[]"},
        [*ASK, "menu"],
        f"words: {HASHES_FILE}: isn't a JSON object",
    ),
}


def put(root: Path, files: dict[str, str]) -> None:
    """Write each file, with the folders it is in."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(text.encode(errors="surrogateescape"))  # "\udcff" is the byte ff


def there(root: Path) -> dict[str, str]:
    """Read every file in the folder, the hidden ones too."""
    files = [path for path in root.rglob("*") if path.is_file()]
    return {str(path.relative_to(root)): path.read_bytes().decode(errors="surrogateescape") for path in files}


def run(root: Path, argv: list[str], within: str = ".") -> tuple[int, str]:
    """Run main() in the folder, or one inside it, at noon; gives the exit code, and what it printed, less the root."""
    printed = io.StringIO()
    clock = mock.patch.object(words, "datetime")
    with contextlib.chdir(root / within), contextlib.redirect_stdout(printed), clock as now:
        now.now.return_value.astimezone.return_value = datetime.fromisoformat(NOON).replace(microsecond=5)
        code = words.main(argv)
    return code, printed.getvalue().replace(f"{root.resolve()}/", "")


class TestMain(unittest.TestCase):
    """main() prints what the command gives and keeps it, or prints one line that says why not and changes no file."""

    def test_main_succeeds_with_add(self) -> None:
        """Each entry is kept once, exactly as given, and its id is printed."""
        for name, (before, given, printed, after) in ADDED.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                files = before | {"a.json": json.dumps(given, ensure_ascii=False)}
                put(Path(folder), files)

                # Act
                result = run(Path(folder), ADD)

                # Assert
                self.assertEqual((result, there(Path(folder))), ((0, printed), files | {"words.json": after}))

    def test_main_succeeds_with_add_while_another_writes(self) -> None:
        """A command waits for the one before it, so what both add is kept."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            files = {"a.json": json.dumps([GREY])}
            put(Path(folder), files)
            results = []
            second = threading.Thread(target=lambda: results.append(run(Path(folder), ADD)))
            first = os.open(folder, os.O_RDONLY)
            fcntl.flock(first, fcntl.LOCK_SH)  # only a command that lets no other in waits for this

            # Act
            second.start()
            second.join(0.1)  # time enough to go wrong, if it didn't wait
            put(Path(folder), {"words.json": kept(WANT)})
            os.close(first)
            second.join()

            # Assert
            after = files | {"words.json": kept(WANT, GREY)}
            self.assertEqual((results, there(Path(folder))), ([(0, "W2\n")], after))

    def test_main_succeeds_with_version(self) -> None:
        """The version is the same however the paths are written."""
        for name, (within, file, paths) in WRITTEN.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                put(Path(folder), MENU)
                (Path(folder) / "here").symlink_to(".")

                # Act
                result = run(
                    Path(folder), [each.replace("<root>", folder) for each in ["version", file, *paths]], within
                )

                # Assert
                self.assertEqual(result, (0, f"{VERSION}\n"))

    def test_main_succeeds_with_approve(self) -> None:
        """The approval is kept with its exact words and each file's hash."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            files = MENU | {"go.txt": EXACT, "words.json": kept(GO), HASHES_FILE: "{}"}
            put(Path(folder), files)

            # Act
            result = run(Path(folder), [*APPROVE, VERSION, f"{folder}/menu"])

            # Assert
            after = there(Path(folder))
            hashes = json.loads(after.pop("words.json.versions/W2.json"))
            self.assertEqual(
                (result, after, hashes), ((0, "Approved: W2\n"), files | {"words.json": kept(GO, GO)}, HASHES)
            )

    def test_main_succeeds_with_approved(self) -> None:
        """An approval stands while nothing it covers has changed."""
        for name, since in STANDS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                self.approve_then(Path(folder), since)

                # Act
                result = run(Path(folder), [*ASK, *since.asked])

                # Assert
                self.assertEqual(result, (0, "Approved: W1\n"))

    def test_main_succeeds_with_notes(self) -> None:
        """The notes are the entries as they were kept."""
        for name, (file, since, noted) in NOTED.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                put(Path(folder), {"words.json": file})

                # Act
                result = run(Path(folder), [*NOTE, *since])

                # Assert
                asked = [{"id": number, "at": NOON} | each for number, each in noted]
                printed = json.dumps(asked, indent=2, ensure_ascii=False) + "\n"
                self.assertEqual((result, there(Path(folder))), ((0, printed), {"words.json": file}))

    def test_main_fails(self) -> None:
        """One line says what is wrong, and every file is as it was."""
        for name, (files, argv, line) in REFUSED.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                put(Path(folder), files)

                # Act
                result = run(Path(folder), argv)

                # Assert
                self.assertEqual((result, there(Path(folder))), ((1, f"{line}\n"), files))

    def test_main_fails_with_approved(self) -> None:
        """An approval lapses once anything it covers has changed, and the line names what."""
        for name, (since, changed) in LAPSES.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                self.approve_then(Path(folder), since)

                # Act
                result = run(Path(folder), [*ASK, *since.asked])

                # Assert
                self.assertEqual(result, (1, f"Not approved: changed since W1: {changed}\n"))

    def test_main_fails_with_approved_through_links(self) -> None:
        """What a link in the folder leads to is covered, a file or a folder, but not the folder it is itself in."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            put(Path(folder), MENU | {"kitchen/tea.txt": "Hot"})
            (Path(folder) / "menu" / "all").symlink_to("../kitchen")
            (Path(folder) / "menu" / "tea").symlink_to("../kitchen/tea.txt")
            (Path(folder) / "menu" / "up").symlink_to("..")
            (Path(folder) / "kitchen" / "again").symlink_to(".")
            self.approve_then(Path(folder), Since({"kitchen/tea.txt": "Cold"}))

            # Act
            result = run(Path(folder), [*ASK, "menu"])

            # Assert
            self.assertEqual(result, (1, "Not approved: changed since W1: menu/all/tea.txt, menu/tea\n"))

    def test_main_fails_with_a_full_disk(self) -> None:
        """words.json is as it was when the new one can't take its place."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            files = {"a.json": json.dumps([GREY]), "words.json": kept(WANT)}
            put(Path(folder), files)
            full = OSError(errno.ENOSPC, "No space left on device")

            # Act
            with mock.patch.object(Path, "replace", side_effect=full):
                result = run(Path(folder), ADD)

            # Assert
            after = files | {".words.json.part": kept(WANT, GREY)}
            self.assertEqual(
                (result, there(Path(folder))), ((1, "words: words.json: No space left on device\n"), after)
            )

    def approve_then(self, root: Path, since: Since) -> None:
        """Approve the menu by the command itself, then do what happened since."""
        put(root, MENU | since.before | {"go.txt": "go"})
        _, shown = run(root, ["version", "words.json", *since.covers])
        self.assertEqual(run(root, [*APPROVE, shown.strip(), *since.covers]), (0, "Approved: W1\n"))
        put(root, since.files)
        for name in since.gone:
            (root / name).unlink()


if __name__ == "__main__":
    unittest.main()
