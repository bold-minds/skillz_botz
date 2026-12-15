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
PLUGIN = {"made/.claude-plugin/plugin.json": "{}"}
OUT = "made/skills/name-it"  # the skill's folder

# Each case: the files, then the rows they list as (id, source, text).
LISTED = {
    "prose is split into its sentences, whatever letter the next one starts with": (
        {JOB: "Name the branch. use the task's title.\n"},
        [("R1", "job.md", "Name the branch."), ("R2", "job.md", "use the task's title.")],
    ),
    "a sentence doesn't end at an abbreviation": (
        {JOB: "Use a type, e.g. Fix.\n"},
        [("R1", "job.md", "Use a type, e.g. Fix.")],
    ),
    "a # heading is one row, as written": (
        {JOB: "# The job\n\nName it.\n"},
        [("R1", "job.md", "# The job"), ("R2", "job.md", "Name it.")],
    ),
    "a code block is one row, as written": (
        {JOB: "Run:\n```sh\ngit log\n```\n"},
        [("R1", "job.md", "Run:"), ("R2", "job.md", "```sh\ngit log\n```")],
    ),
    "a table line is one row, as written, and the line under the header gets none": (
        {JOB: "| Type | For |\n|---|---|\n| fix | a bug |\n"},
        [("R1", "job.md", "| Type | For |"), ("R2", "job.md", "| fix | a bug |")],
    ),
    "each frontmatter line is its own row": (
        {JOB: "---\nname: name-branch\ndescription: Name a branch.\n---\nBody.\n"},
        [
            ("R1", "job.md", "name: name-branch"),
            ("R2", "job.md", "description: Name a branch."),
            ("R3", "job.md", "Body."),
        ],
    ),
    "the frontmatter's hooks and the lines under them give no row": (
        {
            JOB: "Name it.\n",
            f"{OUT}/SKILL.md": "---\nmodel: haiku\nhooks:\n  Stop:\n    - once: true\neffort: low\n---\n",
        },
        [("R1", "job.md", "Name it."), ("R2", "old:SKILL.md", "model: haiku"), ("R3", "old:SKILL.md", "effort: low")],
    ),
    "a line that starts like an HTML tag is prose": (
        {JOB: "<summary>\nNever add a greeting. Always sign off.\n"},
        [("R1", "job.md", "<summary> Never add a greeting."), ("R2", "job.md", "Always sign off.")],
    ),
    "the sources' files come in name order": (
        {"sources/words.md": "Second.\n", JOB: "First.\n"},
        [("R1", "job.md", "First."), ("R2", "words.md", "Second.")],
    ),
    "a row listed before keeps its id and its ruling; a new row gets the next id; a ruling with no row goes": (
        {
            JOB: "Name it. Keep it short.\n",
            "sources/sentences.json": '[{"id": "R7", "source": "job.md", "text": "Keep it short."}]',
            "sources/rulings.json": '{"R7": {"goes_to": "check"}, "R2": {"goes_to": "drop"}}',
        },
        [("R8", "job.md", "Name it."), ("R7", "job.md", "Keep it short.")],
    ),
    "the settings are kept, and aren't counted as a ruling": (
        {JOB: "Name it.\n", "sources/rulings.json": '{"settings": {"model": "haiku", "effort": "low"}}'},
        [("R1", "job.md", "Name it.")],
    ),
    "the old skill's .md files follow the sources', each source after old:": (
        {JOB: "New.\n", f"{OUT}/SKILL.md": "Old.\n"},
        [("R1", "job.md", "New."), ("R2", "old:SKILL.md", "Old.")],
    ),
    "any other file of the old skill is one row, naming it": (
        {JOB: "New.\n", f"{OUT}/scripts/check_branch.py": "print('OK')\n"},
        [("R1", "job.md", "New."), ("R2", "old:scripts/check_branch.py", "The file scripts/check_branch.py")],
    ),
    "the old skill's skipped folders and hidden files are left out": (
        {JOB: "New.\n", f"{OUT}/tests/e2e/job.md": "Not listed.\n", f"{OUT}/.notes.md": "Not listed.\n"},
        [("R1", "job.md", "New.")],
    ),
}

# Each case: the files, the sources folder, the skill's folder, then the line printed. `{root}` is the case's folder.
STOPPED = {
    "the sources hold a file that isn't .md": (
        {JOB: "Name it.\n", "sources/notes.txt": "Keep it short.\n"},
        "sources",
        OUT,
        "{root}/sources holds notes.txt; it takes only .md files, so take them out",
    ),
    "the sources sit inside the skill's folder": (
        {f"{OUT}/sources/job.md": "Name it.\n"},
        f"{OUT}/sources",
        OUT,
        f"{{root}}/{OUT}/sources is inside {{root}}/{OUT}; keep the sources outside the skill's folder",
    ),
    "the skill's folder isn't named action-object": (
        {JOB: "Name it.\n"},
        "sources",
        "made/skills/namer",
        "{root}/made/skills/namer isn't named action-object, two lowercase words and a hyphen; rename it",
    ),
    "the skill's folder isn't in a skills folder": (
        {JOB: "Name it.\n"},
        "sources",
        "made/name-it",
        "{root}/made/name-it isn't in a plugin's skills folder, where its hook is found; give <plugin>/skills/<name>",
    ),
    "the skills folder isn't in a plugin": (
        {JOB: "Name it.\n"},
        "sources",
        "skills/name-it",
        "{root}/skills/name-it isn't in a plugin's skills folder, where its hook is found; give <plugin>/skills/<name>",
    ),
    "the job file gives no row": (
        {"sources/words.md": "Keep it short.\n"},
        "sources",
        OUT,
        "{root}/sources/job.md must say what the skill does and when it is used",
    ),
    "a .md file isn't UTF-8 text": (
        {JOB: "Name it.\n", "sources/words.md": "Caf\udce9s close at 5.\n"},
        "sources",
        OUT,
        "{root}/sources/words.md isn't UTF-8 text",
    ),
}


def write(root: Path, files: dict[str, str]) -> None:
    """Write a case's files under its folder; a lone surrogate in a text becomes a byte that isn't UTF-8."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8", errors="surrogateescape")


class TestMain(unittest.TestCase):
    """main() lists the rows into sentences.json and keeps their rulings, or says what stops it."""

    def test_main_succeeds(self) -> None:
        """Each text becomes a row; the rulings kept are those of rows still listed; the counts are printed."""
        for name, (files, listed) in LISTED.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, PLUGIN | files)
                path = root / "sources" / "sentences.json"
                rows = [{"id": row, "source": source, "text": text} for row, source, text in listed]
                before = json.loads(files.get("sources/rulings.json", "{}"))
                kept = {row: before[row] for row, _, _ in listed if row in before}
                settings = {key: before[key] for key in before if key == "settings"}
                printed = io.StringIO()

                # Act
                with contextlib.redirect_stdout(printed):
                    code = list_rules.main([str(root / "sources"), str(root / OUT)])

                # Assert
                rulings = json.loads(path.with_name("rulings.json").read_text(encoding="utf-8"))
                self.assertEqual(
                    (code, printed.getvalue(), json.loads(path.read_text(encoding="utf-8")), rulings),
                    (0, f"list-rules: {len(rows)} rows in {path}, {len(kept)} already ruled\n", rows, settings | kept),
                )

    def test_main_fails(self) -> None:
        """When the listing stops, the line says why and nothing is written."""
        for name, (files, sources, out, line) in STOPPED.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, PLUGIN | files)
                printed = io.StringIO()

                # Act
                with contextlib.redirect_stdout(printed):
                    code = list_rules.main([str(root / sources), str(root / out)])

                # Assert
                written = (root / sources / "sentences.json").exists()
                self.assertEqual(
                    (code, printed.getvalue(), written),
                    (1, f"list-rules: {line.format(root=root)}\n", False),
                )


if __name__ == "__main__":
    unittest.main()
