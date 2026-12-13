# Copyright 2026 Bold Minds
"""list_rules.py: every sentence of a skill's sources becomes a row to rule, and a rerun keeps the rulings."""

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from types import ModuleType

HERE = Path(__file__).resolve().parents[1]


def load() -> ModuleType:
    """Import list_rules.py by its path.

    Returns:
        The module.

    Raises:
        ImportError: when the script can't be found.

    """
    spec = importlib.util.spec_from_file_location("list_rules", HERE / "list_rules.py")
    if spec is None or spec.loader is None:
        raise ImportError(HERE)
    module = importlib.util.module_from_spec(spec)
    sys.modules["list_rules"] = module
    spec.loader.exec_module(module)
    return module


list_rules = load()

WORDS = """# My words

Keep it short. Say why!
Write in plain words,
wrapped over two lines.

- A list item.
1. A numbered item? Yes.

| Rule | Where |
|---|---|
| one row | here |

```
a code block
stays whole
```
"""

OLD_SKILL = """---
name: do-thing
description: Do a thing.
---

# Do thing

1. Read the input.
"""


class ListTest(unittest.TestCase):
    """A sources folder and a skill folder, built fresh for each test."""

    def setUp(self) -> None:
        """Build the folders: the job and the owner's words, and a skill as it was."""
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.sources = root / "sources"
        self.sources.mkdir()
        (self.sources / "job.md").write_text("# The job\n\nDo a thing. Use it daily.\n", encoding="utf-8")
        (self.sources / "words.md").write_text(WORDS, encoding="utf-8")
        self.skill = root / "do-thing"

    def tearDown(self) -> None:
        """Remove the temporary folder."""
        self.tmp.cleanup()

    def run_main(self, *args: str) -> tuple[str, int]:
        """Run list_rules.py's main, the sources and skill folders by default.

        Returns:
            What it printed and its exit code.

        """
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = list_rules.main(list(args) or [str(self.sources), str(self.skill)])
        return out.getvalue(), code

    def rows(self) -> list[dict[str, Any]]:
        """Read the rows list_rules.py wrote.

        Returns:
            The rows.

        """
        return json.loads((self.sources / "rulings.json").read_text(encoding="utf-8"))["rows"]

    def texts(self) -> list[tuple[str, str, str]]:
        """Give each row's id, source and text.

        Returns:
            The triples, in order.

        """
        return [(row["id"], row["source"], row["text"]) for row in self.rows()]


class TestFirstRun(ListTest):
    """The first run lists the sources, then the skill as it was."""

    def test_a_row_per_sentence_job_first(self) -> None:
        """Sentences split, a line wrapped mid-sentence joins the next, list markers go, tables and code stay whole."""
        printed, code = self.run_main()
        self.assertEqual(
            self.texts(),
            [
                ("R1", "job.md:3", "Do a thing."),
                ("R2", "job.md:3", "Use it daily."),
                ("R3", "words.md:3", "Keep it short."),
                ("R4", "words.md:3", "Say why!"),
                ("R5", "words.md:4", "Write in plain words, wrapped over two lines."),
                ("R6", "words.md:7", "A list item."),
                ("R7", "words.md:8", "A numbered item?"),
                ("R8", "words.md:8", "Yes."),
                ("R9", "words.md:12", "| one row | here |"),
                ("R10", "words.md:14", "```\na code block\nstays whole\n```"),
            ],
        )
        self.assertEqual((printed, code), ("list-rules: 10 rows, 10 new, 10 to rule\n", 0))

    def test_every_row_starts_unruled(self) -> None:
        """Each row has every field of config/sort.json, the ruling fields empty."""
        self.run_main()
        row = self.rows()[0]
        self.assertEqual(list(row), list_rules.CONFIG["row_fields"])
        self.assertEqual({row[f] for f in ("goes_to", "why", "file", "line", "question")}, {""})

    def test_the_skill_as_it_was_becomes_old_rows(self) -> None:
        """Its .md files' frontmatter lines and sentences, and its rules.json's rules, sourced `old:`; not its tests."""
        (self.skill / "tests" / "e2e").mkdir(parents=True)
        (self.skill / "tests" / "e2e" / "task.md").write_text("A test's input.\n", encoding="utf-8")
        (self.skill / "SKILL.md").write_text(OLD_SKILL, encoding="utf-8")
        rules = [{"id": "C1", "rule": "the output is one line"}, {"id": "C2"}, "not a rule"]
        (self.skill / "rules.json").write_text(json.dumps(rules), encoding="utf-8")
        self.run_main()
        self.assertEqual(
            self.texts()[10:],
            [
                ("R11", "old:SKILL.md:2", "name: do-thing"),
                ("R12", "old:SKILL.md:3", "description: Do a thing."),
                ("R13", "old:SKILL.md:8", "Read the input."),
                ("R14", "old:rules.json:C1", "the output is one line"),
            ],
        )
        old = json.loads((self.sources / "rulings.json").read_text(encoding="utf-8"))["old"]
        self.assertEqual(old, [{"source": r[1], "text": r[2]} for r in self.texts()[10:]])

    def test_one_rule_per_line(self) -> None:
        """Rules on lines of their own, no blank line between them, each get their own line number."""
        (self.sources / "words.md").write_text("One rule.\nTwo rules:\nThree, wrapped\nover a line.\n", "utf-8")
        self.run_main()
        self.assertEqual(
            self.texts()[2:],
            [
                ("R3", "words.md:1", "One rule."),
                ("R4", "words.md:2", "Two rules:"),
                ("R5", "words.md:3", "Three, wrapped over a line."),
            ],
        )


class TestRerun(ListTest):
    """A rerun keeps what was ruled and follows the owner's words."""

    def test_rulings_stay_new_words_get_rows_gone_words_lose_theirs(self) -> None:
        """A kept sentence keeps its ruling; a new one gets the next id; old and added rows stay."""
        self.skill.mkdir()
        (self.skill / "SKILL.md").write_text(OLD_SKILL, encoding="utf-8")
        self.run_main()
        rows = self.rows()
        rows[0] |= {"goes_to": "teach", "why": "the job"}
        rows.append({"id": "A1", "source": "job", "text": "an added rule", "goes_to": "check"})
        (self.sources / "rulings.json").write_text(json.dumps({"rows": rows}), encoding="utf-8")
        (self.sources / "words.md").write_text("Keep it short.\nA new rule.\n", encoding="utf-8")
        printed, code = self.run_main()
        kept = self.rows()
        self.assertEqual(
            [(r["id"], r["text"]) for r in kept],
            [
                ("R1", "Do a thing."),
                ("R2", "Use it daily."),
                ("R3", "Keep it short."),
                ("R14", "A new rule."),
                ("R11", "name: do-thing"),
                ("R12", "description: Do a thing."),
                ("R13", "Read the input."),
                ("A1", "an added rule"),
            ],
        )
        self.assertEqual((kept[0]["goes_to"], kept[0]["why"], kept[2]["source"]), ("teach", "the job", "words.md:1"))
        self.assertEqual((printed, code), ("list-rules: 8 rows, 1 new, 6 to rule\n", 0))

    def test_a_sentence_written_twice_keeps_both_rulings(self) -> None:
        """Two rows of the same sentence each keep their ruling, run after run."""
        (self.sources / "words.md").write_text("Keep it short.\n\nKeep it short.\n", encoding="utf-8")
        self.run_main()
        self.edit_rulings({"R3": "teach", "R4": "drop"})
        self.run_main()
        self.run_main()
        self.assertEqual([(r["id"], r["goes_to"]) for r in self.rows()[2:]], [("R3", "teach"), ("R4", "drop")])

    def test_old_sentences_stay_listed(self) -> None:
        """The old skill's sentences, listed on the first run, are kept under `old` on every run after."""
        self.skill.mkdir()
        (self.skill / "SKILL.md").write_text(OLD_SKILL, encoding="utf-8")
        self.run_main()
        (self.skill / "SKILL.md").write_text("# Rewritten\n\nNew text.\n", encoding="utf-8")
        self.run_main()
        old = json.loads((self.sources / "rulings.json").read_text(encoding="utf-8"))["old"]
        self.assertEqual(
            [entry["text"] for entry in old], ["name: do-thing", "description: Do a thing.", "Read the input."]
        )

    def edit_rulings(self, goes_to: dict[str, str]) -> None:
        """Rule rows by id, keeping the rest of the file."""
        data = json.loads((self.sources / "rulings.json").read_text(encoding="utf-8"))
        for row in data["rows"]:
            row["goes_to"] = goes_to.get(row["id"], row["goes_to"])
        (self.sources / "rulings.json").write_text(json.dumps(data), encoding="utf-8")


class TestStops(ListTest):
    """What stops it before anything is written."""

    def test_no_job_file(self) -> None:
        """A sources folder without job.md prints Missing and writes nothing."""
        (self.sources / "job.md").unlink()
        printed, code = self.run_main()
        self.assertEqual(
            (printed, code),
            ("Missing: sources: a folder holding job.md, what the skill does and when it is used\n", 1),
        )
        self.assertFalse((self.sources / "rulings.json").exists())

    def test_wrong_arguments(self) -> None:
        """One folder instead of two prints the usage."""
        self.assertEqual(
            self.run_main(str(self.sources)), ("usage: list_rules.py <sources folder> <skill folder>\n", 1)
        )


if __name__ == "__main__":
    unittest.main()
