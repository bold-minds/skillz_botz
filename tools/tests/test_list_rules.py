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
    "prose is split into its sentences": (
        {JOB: "Name the branch. Use the task's title.\n"},
        [("job.md", "Name the branch."), ("job.md", "Use the task's title.")],
    ),
    "a sentence doesn't end at an abbreviation": (
        {JOB: "Use a type, e.g. Fix.\n"},
        [("job.md", "Use a type, e.g. Fix.")],
    ),
    "a # heading gets no row": ({JOB: "# The job\n\nName it.\n"}, [("job.md", "Name it.")]),
    "a code block is one row, as written": (
        {JOB: "Run:\n```sh\ngit log\n```\n"},
        [("job.md", "Run:"), ("job.md", "```sh\ngit log\n```")],
    ),
    "a table line is one row, as written, and the line under the header gets none": (
        {JOB: "| Type | For |\n|---|---|\n| fix | a bug |\n"},
        [("job.md", "| Type | For |"), ("job.md", "| fix | a bug |")],
    ),
    "the sources' files come in name order": (
        {"sources/words.md": "Second.\n", JOB: "First.\n"},
        [("job.md", "First."), ("words.md", "Second.")],
    ),
    "rulings left from an earlier run are taken away": (
        {JOB: "Name it.\n", "sources/rulings.json": '{"R1": {"goes_to": "teach"}}'},
        [("job.md", "Name it.")],
    ),
    "the old skill's .md files follow the sources', each source after old:": (
        {JOB: "New.\n", "out/SKILL.md": "Old.\n"},
        [("job.md", "New."), ("old:SKILL.md", "Old.")],
    ),
    "any other file of the old skill is one row, naming it": (
        {JOB: "New.\n", "out/scripts/check_branch.py": "print('OK')\n"},
        [("job.md", "New."), ("old:scripts/check_branch.py", "The file scripts/check_branch.py")],
    ),
    "the old skill's skipped folders and hidden files are left out": (
        {JOB: "New.\n", "out/tests/e2e/job.md": "Not listed.\n", "out/.notes.md": "Not listed.\n"},
        [("job.md", "New.")],
    ),
}

# Each case: the files, then the line printed, `{root}` standing for the case's folder.
STOPPED = {
    "the sources hold a file that isn't .md": (
        {JOB: "Name it.\n", "sources/notes.txt": "Keep it short.\n"},
        "{root}/sources holds notes.txt; it takes only .md files, so take them out",
    ),
    "the job file gives no row": (
        {"sources/words.md": "Keep it short.\n"},
        "{root}/sources/job.md must say what the skill does and when it is used",
    ),
}


def write(root: Path, files: dict[str, str]) -> None:
    """Write a case's files under its folder."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")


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
                    (code, printed.getvalue(), json.loads(path.read_text(encoding="utf-8")), old_rulings),
                    (0, f"list-rules: {len(rows)} rows in {path}\n", rows, False),
                )

    def test_main_fails(self) -> None:
        """When the listing stops, the line says why and nothing is written."""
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
                self.assertEqual(
                    (code, printed.getvalue(), written),
                    (1, f"list-rules: {line.format(root=root)}\n", False),
                )


if __name__ == "__main__":
    unittest.main()
