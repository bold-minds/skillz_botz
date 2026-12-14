# Copyright 2026 Bold Minds
"""Unit tests for tools/list_rules.py: each case's files in a fresh folder, then all main() prints and writes."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from tools import list_rules

JOB = "sources/job.md"

# Each case: the files, then the rows they list as (source, text). The skill's folder is `out`.
LISTED = {
    "a paragraph's wrapped lines join, then split at each sentence's end, however wide the gap": (
        {JOB: "Write a standup\nnote. Use it each morning!  Is it short?\nKeep it so.\n"},
        [
            ("job.md", "Write a standup note."),
            ("job.md", "Use it each morning!"),
            ("job.md", "Is it short?"),
            ("job.md", "Keep it so."),
        ],
    ),
    "a blank line ends a paragraph, and a sentence needs no full stop": (
        {JOB: "Name the branch\n\nfrom the task's title\n"},
        [("job.md", "Name the branch"), ("job.md", "from the task's title")],
    ),
    "a sentence doesn't end before a small letter, at an abbreviation or inside a number or a name": (
        {JOB: "Run it. then stop. Use a type, e.g. Fix, i.e. One word, vs. Two. Python 3.14 reads notes.md too.\n"},
        [
            ("job.md", "Run it. then stop."),
            ("job.md", "Use a type, e.g. Fix, i.e. One word, vs. Two."),
            ("job.md", "Python 3.14 reads notes.md too."),
        ],
    ),
    "closing marks stay with their sentence": (
        {JOB: "Blocked says “none.” Call it 'done.' (Read it.) **Never push.** _Always pull._ `git log`. Stop.\n"},
        [
            ("job.md", "Blocked says “none.”"),
            ("job.md", "Call it 'done.'"),
            ("job.md", "(Read it.)"),
            ("job.md", "**Never push.**"),
            ("job.md", "_Always pull._"),
            ("job.md", "`git log`."),
            ("job.md", "Stop."),
        ],
    ),
    "the next sentence may start with anything but a small letter": (
        {JOB: "Reply. <type> is one. $5 is the cap. /run does it. ✅ means merged. Écrivez. 3 at most. `x` is set.\n"},
        [
            ("job.md", "Reply."),
            ("job.md", "<type> is one."),
            ("job.md", "$5 is the cap."),
            ("job.md", "/run does it."),
            ("job.md", "✅ means merged."),
            ("job.md", "Écrivez."),
            ("job.md", "3 at most."),
            ("job.md", "`x` is set."),
        ],
    ),
    "each list item, numbered step and quote is its own text, its marker off and its wrapped line joined": (
        {JOB: "Do:\n- Read it.\n  Then stop.\n  * Pick one\n+ Slug it\n\n1. Run it\n2. Reply\n\n> Keep\n> it short\n"},
        [
            ("job.md", "Do:"),
            ("job.md", "Read it."),
            ("job.md", "Then stop."),
            ("job.md", "Pick one"),
            ("job.md", "Slug it"),
            ("job.md", "Run it"),
            ("job.md", "Reply"),
            ("job.md", "Keep it short"),
        ],
    ),
    "a wrapped line that starts with a number keeps the number": (
        {JOB: "Keep the whole note under\n120. Blocked says none.\n"},
        [("job.md", "Keep the whole note under 120."), ("job.md", "Blocked says none.")],
    ),
    "a # heading gets no row; text over a line of dashes does, and so does a line that only starts with #": (
        {JOB: "# The job\nName it\n\n## When\n\nKeep it short.\n---\n#1 comes first\n"},
        [("job.md", "Name it"), ("job.md", "Keep it short."), ("job.md", "#1 comes first")],
    ),
    "a fenced code block is one row, as written, the words on its opening line too": (
        {JOB: "Run:\n```sh keys: sha\ngit log. Then\n\ngo\n```\nStop.\n"},
        [("job.md", "Run:"), ("job.md", "```sh keys: sha\ngit log. Then\n\ngo\n```"), ("job.md", "Stop.")],
    ),
    "a code block in a list item, and an indented one, are each one row": (
        {JOB: "- As:\n  ~~~\n  Done: <x>\n  ~~~\n\nOr:\n\n    Next\n    Blocked\n\nStop.\n"},
        [
            ("job.md", "As:"),
            ("job.md", "~~~\n  Done: <x>\n  ~~~"),
            ("job.md", "Or:"),
            ("job.md", "Next\n    Blocked"),
            ("job.md", "Stop."),
        ],
    ),
    "a fence that never closes takes the rest of the file into its row, so nothing is lost": (
        {JOB: "Run:\n```\ngit log\n\nKeep it short. Never push.\n"},
        [("job.md", "Run:"), ("job.md", "```\ngit log\n\nKeep it short. Never push.")],
    ),
    "a table line is one row, as written, even with more cells than the header; the line under it gets none": (
        {JOB: "| Type | For |\n|---|---|\n| fix | A bug. Use it. | Never on main. |\n| docs | The docs |\n"},
        [
            ("job.md", "| Type | For |"),
            ("job.md", "| fix | A bug. Use it. | Never on main. |"),
            ("job.md", "| docs | The docs |"),
        ],
    ),
    "an HTML block is one row, whole": (
        {JOB: "Name it.\n\n<!-- Never ship this. Ever. -->\n\nStop.\n"},
        [("job.md", "Name it."), ("job.md", "<!-- Never ship this. Ever. -->"), ("job.md", "Stop.")],
    ),
    "a line no block claims, such as a link's definition, is its own row": (
        {JOB: 'See the [guide].\n\n[guide]: format.md "Never paste raw hashes."\n[Blocked]: none\n\nStop.\n'},
        [
            ("job.md", "See the [guide]."),
            ("job.md", '[guide]: format.md "Never paste raw hashes."'),
            ("job.md", "[Blocked]: none"),
            ("job.md", "Stop."),
        ],
    ),
    "a file may start with a byte order mark": ({JOB: "﻿Name it.\n"}, [("job.md", "Name it.")]),
    "each frontmatter line is its own text, a # line too, at the file's start only": (
        {JOB: "---\nname: x-y\n# Keep it.\ndescription: Name it. Use it.\n---\nBody\n\n---\nnot: front\n---\n"},
        [
            ("job.md", "name: x-y"),
            ("job.md", "# Keep it."),
            ("job.md", "description: Name it."),
            ("job.md", "Use it."),
            ("job.md", "Body"),
            ("job.md", "not: front"),
        ],
    ),
    "the sources' .md files come in name order; an empty or hidden one lists nothing, and old rulings go": (
        {
            "sources/words.md": "Second.\n",
            JOB: "First.\n",
            "sources/empty.md": "",
            "sources/.notes.md": "Not listed.\n",
            "sources/sentences.json": "[]",
            "sources/rulings.json": '{"R1": {"goes_to": "teach"}}',
        },
        [("job.md", "First."), ("words.md", "Second.")],
    ),
    "the old skill's files follow in name order: a .md file by its sentences, any other by its name": (
        {
            JOB: "New.\n",
            "out/SKILL.md": "Old. Older.\n",
            "out/references/types.md": "Oldest.\n",
            "out/references/tests": "",
            "out/rules.json": "[]",
            "out/scripts/check_branch.py": "\udcff",
        },
        [
            ("job.md", "New."),
            ("old:SKILL.md", "Old."),
            ("old:SKILL.md", "Older."),
            ("old:references/tests", "The file references/tests"),
            ("old:references/types.md", "Oldest."),
            ("old:rules.json", "The file rules.json"),
            ("old:scripts/check_branch.py", "The file scripts/check_branch.py"),
        ],
    ),
    "nothing in the old skill's skipped or hidden folders is listed, at any depth, nor a hidden file": (
        {
            JOB: "New.\n",
            "out/tests/e2e/case/sources/job.md": "Not listed.\n",
            "out/scripts/__pycache__/check.pyc": "",
            "out/.git/notes.md": "Not listed.\n",
            "out/.hidden": "",
        },
        [("job.md", "New.")],
    ),
}

# Each case: the files, then the line printed, `{root}` standing for the case's folder.
NO_JOB = "{root}/sources/job.md must say what the skill does and when it is used"
EXTRA = "{root}/sources holds WORDS.MD, more.md, notes.txt; it takes only .md files, so rename them or take them out"
STOPPED = {
    "the sources hold no job file": ({"sources/words.md": "Keep it short.\n", "sources/rulings.json": "{}"}, NO_JOB),
    "the sources folder isn't there": ({"out/SKILL.md": "Old.\n"}, NO_JOB),
    "the job file is empty": ({JOB: "", "sources/words.md": "Keep it short.\n"}, NO_JOB),
    "the job file holds only a heading": ({JOB: "# Name a git branch\n"}, NO_JOB),
    "the sources hold files that aren't .md, and a folder": (
        {JOB: "New.\n", "sources/notes.txt": "", "sources/WORDS.MD": "", "sources/more.md/deep.md": "Deep.\n"},
        EXTRA,
    ),
    "one of the sources isn't UTF-8 text": (
        {JOB: "New.\n", "sources/words.md": "Caf\udce9s close at 5.\n", "sources/rulings.json": "{}"},
        "{root}/sources/words.md isn't UTF-8 text",
    ),
    "a .md file of the old skill isn't UTF-8 text": (
        {JOB: "New.\n", "out/SKILL.md": "\udcff"},
        "{root}/out/SKILL.md isn't UTF-8 text",
    ),
}


def write(root: Path, files: dict[str, str]) -> None:
    """Write a case's files under its folder; a lone surrogate in a text becomes a byte that isn't UTF-8."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8", errors="surrogateescape")


class TestMain(unittest.TestCase):
    """main() lists the rows into sentences.json, or says what stops it."""

    def test_main_succeeds(self) -> None:
        """Each text of the sources and the old skill becomes a row; old rulings go; the count is printed."""
        for name, (files, listed) in LISTED.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, files)
                path = root / "sources" / "sentences.json"
                rows = [{"id": f"R{n}", "source": source, "text": text} for n, (source, text) in enumerate(listed, 1)]
                printed = io.StringIO()

                # Act
                with contextlib.redirect_stdout(printed):
                    code = list_rules.main([str(root / "sources"), str(root / "out")])

                # Assert
                old_rulings = path.with_name("rulings.json").exists()
                self.assertEqual(
                    (code, printed.getvalue(), path.read_text(encoding="utf-8"), old_rulings),
                    (
                        0,
                        f"list-rules: {len(rows)} rows in {path}\n",
                        json.dumps(rows, indent=2, ensure_ascii=False) + "\n",
                        False,
                    ),
                )

    def test_main_fails(self) -> None:
        """When the listing stops, the line says why, nothing is written and old rulings stay."""
        for name, (files, line) in STOPPED.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, files)
                printed = io.StringIO()

                # Act
                with contextlib.redirect_stdout(printed):
                    code = list_rules.main([str(root / "sources"), str(root / "out")])

                # Assert
                written = (root / "sources" / "sentences.json").exists()
                old_rulings = (root / "sources" / "rulings.json").exists()
                self.assertEqual(
                    (code, printed.getvalue(), written, old_rulings),
                    (1, f"list-rules: {line.format(root=root)}\n", False, "sources/rulings.json" in files),
                )


if __name__ == "__main__":
    unittest.main()
