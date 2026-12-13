# Copyright 2026 Bold Minds
"""list_rules.py: every sentence of a skill's sources becomes a row to rule, and a rerun keeps the rulings."""

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from dataclasses import dataclass, field
from itertools import starmap
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable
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

JOB = "# The job\n\nDo a thing. Use it daily.\n"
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
JOB_ROWS = [("R1", "job.md:3", "Do a thing."), ("R2", "job.md:3", "Use it daily.")]
WORD_ROWS = [
    ("R3", "words.md:3", "Keep it short."),
    ("R4", "words.md:3", "Say why!"),
    ("R5", "words.md:4", "Write in plain words, wrapped over two lines."),
    ("R6", "words.md:7", "A list item."),
    ("R7", "words.md:8", "A numbered item?"),
    ("R8", "words.md:8", "Yes."),
    ("R9", "words.md:12", "| one row | here |"),
    ("R10", "words.md:14", "```\na code block\nstays whole\n```"),
]
OLD_ROWS = [
    ("R11", "old:SKILL.md:2", "name: do-thing"),
    ("R12", "old:SKILL.md:3", "description: Do a thing."),
    ("R13", "old:SKILL.md:8", "Read the input."),
]


def row(rid: str, source: str, text: str, **ruling: str) -> dict[str, str]:
    """Give a row as list_rules.py writes it, unruled unless a ruling is given.

    Returns:
        The row.

    """
    return dict.fromkeys(list_rules.CONFIG["row_fields"], "") | {"id": rid, "source": source, "text": text} | ruling


def listed(rows: list[tuple[str, str, str]]) -> list[dict[str, str]]:
    """Give what `old` keeps of rows: each one's source and text.

    Returns:
        The entries.

    """
    return [{"source": source, "text": text} for _, source, text in rows]


@dataclass
class Case:
    """A row: the files in the sources and skill folders, and what main prints and writes."""

    name: str
    printed: str
    rulings: dict[str, Any] | None
    files: dict[str, str] = field(default_factory=lambda: {"sources/job.md": JOB, "sources/words.md": WORDS})
    before: Callable[[Path], object] = lambda _: None
    args: list[str] | None = None
    code: int = 0


class ListRulesTest(unittest.TestCase):
    """Each row gets its own sources and skill folders."""

    def act_rows(self, cases: list[Case]) -> list[tuple[str, int, dict[str, Any] | None]]:
        """Write each row's files, do what comes before, then run main on its folders.

        Returns:
            What each run printed, its exit code, and the rulings file it left, if any.

        """
        results = []
        for case in cases:
            root = Path(self.enterContext(tempfile.TemporaryDirectory()))
            (root / "sources").mkdir()
            for name, text in case.files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text, encoding="utf-8")
            case.before(root)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = list_rules.main(case.args or [str(root / "sources"), str(root / "do-thing")])
            path = root / "sources" / "rulings.json"
            results.append((
                out.getvalue(),
                code,
                json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None,
            ))
        return results

    def assert_rows(self, cases: list[Case], results: list[tuple[str, int, dict[str, Any] | None]]) -> None:
        """Assert each row's printed line, exit code and rulings file."""
        for case, result in zip(cases, results, strict=True):
            with self.subTest(case.name):
                self.assertEqual(result, (case.printed, case.code, case.rulings))


def first_run(root: Path, change: Callable[[dict[str, Any]], None]) -> None:
    """Run list_rules once, then change the rulings it wrote, as a sort would."""
    with contextlib.redirect_stdout(io.StringIO()):
        list_rules.main([str(root / "sources"), str(root / "do-thing")])
    path = root / "sources" / "rulings.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def rule(data: dict[str, Any], **goes_to: str) -> None:
    """Rule rows by id."""
    for each in data["rows"]:
        each["goes_to"] = goes_to.get(each["id"], each["goes_to"])


class TestMain(ListRulesTest):
    """main(): list the rows to rule."""

    def test_main_succeeds(self) -> None:
        """A first run lists every sentence of the sources, then of the skill as it was."""
        # Arrange
        cases = [
            Case(
                "a row per sentence: lines wrapped mid-sentence join, list markers go, tables and code stay whole",
                "list-rules: 10 rows, 10 new, 10 to rule\n",
                {"rows": list(starmap(row, JOB_ROWS + WORD_ROWS)), "old": []},
            ),
            Case(
                "one rule per line keeps each line's number",
                "list-rules: 5 rows, 5 new, 5 to rule\n",
                {
                    "rows": [
                        *starmap(row, JOB_ROWS),
                        row("R3", "words.md:1", "One rule."),
                        row("R4", "words.md:2", "Two rules:"),
                        row("R5", "words.md:3", "Three, wrapped over a line."),
                    ],
                    "old": [],
                },
                files={
                    "sources/job.md": JOB,
                    "sources/words.md": "One rule.\nTwo rules:\nThree, wrapped\nover a line.\n",
                },
            ),
            Case(
                "the skill as it was: its .md files and rules.json, not its tests, kept under old too",
                "list-rules: 14 rows, 14 new, 14 to rule\n",
                {
                    "rows": list(
                        starmap(row, [*JOB_ROWS, *WORD_ROWS, *OLD_ROWS, ("R14", "old:rules.json:C1", "one line")])
                    ),
                    "old": listed([*OLD_ROWS, ("R14", "old:rules.json:C1", "one line")]),
                },
                files={
                    "sources/job.md": JOB,
                    "sources/words.md": WORDS,
                    "do-thing/SKILL.md": OLD_SKILL,
                    "do-thing/rules.json": json.dumps([{"id": "C1", "rule": "one line"}, {"id": "C2"}, "no rule"]),
                    "do-thing/tests/e2e/task.md": "A test's input.\n",
                },
            ),
        ]

        # Act
        results = self.act_rows(cases)

        # Assert
        self.assert_rows(cases, results)

    def test_main_succeeds_with_rulings_made(self) -> None:
        """A rerun keeps every ruling still in the sources, adds new sentences, and keeps old and added rows."""

        def changed_words(root: Path) -> None:
            def sort(data: dict[str, Any]) -> None:
                rule(data, R1="teach")
                data["rows"].append({"id": "A1", "source": "job", "text": "an added rule", "goes_to": "check"})

            first_run(root, sort)
            (root / "sources" / "words.md").write_text("Keep it short.\nA new rule.\n", encoding="utf-8")
            (root / "do-thing" / "SKILL.md").write_text("# Rewritten\n\nNew text.\n", encoding="utf-8")

        # Arrange
        cases = [
            Case(
                "a kept sentence keeps its ruling, a new one gets the next id, one gone loses its row",
                "list-rules: 8 rows, 1 new, 6 to rule\n",
                {
                    "rows": [
                        row("R1", "job.md:3", "Do a thing.", goes_to="teach"),
                        row("R2", "job.md:3", "Use it daily."),
                        row("R3", "words.md:1", "Keep it short."),
                        row("R14", "words.md:2", "A new rule."),
                        *starmap(row, OLD_ROWS),
                        row("A1", "job", "an added rule", goes_to="check"),
                    ],
                    "old": listed(OLD_ROWS),
                },
                files={"sources/job.md": JOB, "sources/words.md": WORDS, "do-thing/SKILL.md": OLD_SKILL},
                before=changed_words,
            ),
            Case(
                "a sentence written twice keeps both rulings",
                "list-rules: 4 rows, 0 new, 2 to rule\n",
                {
                    "rows": [
                        *starmap(row, JOB_ROWS),
                        row("R3", "words.md:1", "Keep it short.", goes_to="teach"),
                        row("R4", "words.md:3", "Keep it short.", goes_to="drop"),
                    ],
                    "old": [],
                },
                files={"sources/job.md": JOB, "sources/words.md": "Keep it short.\n\nKeep it short.\n"},
                before=lambda root: first_run(root, lambda data: rule(data, R3="teach", R4="drop")),
            ),
        ]

        # Act
        results = self.act_rows(cases)

        # Assert
        self.assert_rows(cases, results)

    def test_main_fails(self) -> None:
        """It writes nothing when the sources folder has no job, or the folders aren't given."""
        # Arrange
        cases = [
            Case(
                "no job file",
                "Missing: sources: a folder holding job.md, what the skill does and when it is used\n",
                None,
                files={"sources/words.md": WORDS},
                code=1,
            ),
            Case(
                "one folder, not two",
                "usage: list_rules.py <sources folder> <skill folder>\n",
                None,
                args=["x"],
                code=1,
            ),
        ]

        # Act
        results = self.act_rows(cases)

        # Assert
        self.assert_rows(cases, results)


if __name__ == "__main__":
    unittest.main()
