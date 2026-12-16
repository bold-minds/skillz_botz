# Copyright 2026 Bold Minds
"""Unit tests for scripts/list_rules.py: each case's files in a fresh folder, then all main() prints and writes."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import list_rules

JOB = "sources/job.md"
PLUGIN = {"made/.claude-plugin/plugin.json": '{"name": "made"}'}
OUT = "made/skills/name-it"  # the skill's folder
SKILL = {"skill": "made:name-it"}  # what rulings.json says of the skill it is for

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
    "an indented code block keeps its indent, so its comment is no heading": (
        {JOB: "Run:\n\n    # send it\n    git push\n"},
        [("R1", "job.md", "Run:"), ("R2", "job.md", "    # send it\n    git push")],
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
    "the settings are kept beside the rulings": (
        {JOB: "Name it.\n", "sources/rulings.json": '{"settings": {"model": "haiku", "effort": "low"}}'},
        [("R1", "job.md", "Name it.")],
    ),
    "the old skill's .md files follow the sources', each source after old:": (
        {JOB: "New.\n", f"{OUT}/SKILL.md": "Old.\n"},
        [("R1", "job.md", "New."), ("R2", "old:SKILL.md", "Old.")],
    ),
    "any other file of the old skill is one row, naming it": (
        {JOB: "New.\n", f"{OUT}/logo.svg": "<svg/>\n"},
        [("R1", "job.md", "New."), ("R2", "old:logo.svg", "The file logo.svg")],
    ),
    "a hidden file of the old skill is listed, and so is one in a tests folder below the top": (
        {f"{OUT}/.notes.md": "Be brief.\n", f"{OUT}/references/tests/go.md": "Never mock.\n"},
        [("R1", "old:.notes.md", "Be brief."), ("R2", "old:references/tests/go.md", "Never mock.")],
    ),
    "an old skill needs no words beside it": ({f"{OUT}/SKILL.md": "Old.\n"}, [("R1", "old:SKILL.md", "Old.")]),
    "the owner's words may be in .txt files": (
        {"sources/words.txt": "Name it.\n"},
        [("R1", "words.txt", "Name it.")],
    ),
    "the dropped rows an earlier run wrote down aren't words": (
        {JOB: "Name it.\n", "sources/dropped.md": "# Dropped\n"},
        [("R1", "job.md", "Name it.")],
    ),
}

CHECK = '''"""Check a menu.

Every dish has a price.
"""
MOST = 14


class Menu:
    def dishes(self):
        """Count the dishes."""
        def one(dish):
            return 1


if MOST:
    async def prices(menu):
        pass
'''
# Each case: a script's path in the old skill and its text, then its units as (name after the path, from, to).
UNITS = {
    "a .py file is one unit, and so is each function and method in it": (
        ("scripts/check_menu.py", CHECK),
        [(":", 1, 17), (":Menu.dishes", 9, 12), (":prices", 16, 17)],
    ),
    "a .py file Python can't read is one unit": (("check.py", "print 'OK'\n"), [(":", 1, 1)]),
    "an empty .py file is one unit, of one line": (("scripts/__init__.py", ""), [(":", 1, 1)]),
    "any other file in scripts is one unit": (("scripts/count.js", "count()\n// done\n"), [(":", 1, 2)]),
    "a file that starts #! is one unit, wherever it is": (("bin/count", "#!/bin/sh\nwc -l\n"), [(":", 1, 2)]),
}

OLD = {f"{OUT}/SKILL.md": "Old.\n"}
OLD_ROW = {"id": "R1", "source": "old:SKILL.md", "text": "Old."}
NEW = {f"{OUT}/SKILL.md": "New.\n"}  # what a run wrote in its place
RULE = {"unit": "scripts/check_menu.py:prices", "line": 16, "rule": "every dish has a price", "reads": "output"}
RULE_ROW = {"source": "old:scripts/check_menu.py:prices", "text": RULE["rule"], "line": 16, "reads": "output"}
# Each case: the files of the first run, those changed since, then the rows the second run lists.
AGAIN = {
    "the old skill is listed from its copy, not from what was written over it": (
        OLD,
        NEW,
        [OLD_ROW],
    ),
    "a skill written from words alone is no old skill": (
        {JOB: "Name it.\n"},
        NEW,
        [{"id": "R1", "source": "job.md", "text": "Name it."}],
    ),
    "a new sentence gets the next id": (
        OLD,
        NEW | {"sources/words.md": "Keep it short.\n"},
        [{"id": "R2", "source": "words.md", "text": "Keep it short."}, OLD_ROW],
    ),
    "each rule of an old script gets a row, and a unit that has none doesn't": (
        OLD,
        {"sources/old-rules.json": json.dumps([RULE, {"unit": "scripts/check_menu.py:", "none": "only runs it"}])},
        [OLD_ROW, {"id": "R2"} | RULE_ROW],
    ),
}

KEEP = {"id": "R1", "source": "job.md", "text": "Keep it short."}
SAID = {"goes_to": "check", "rule": "B1"}  # a ruling the skill was written from
GONE = {
    "goes_to": "drop",
    "reason": "its words were taken out",
    "question": "The skill still said it. Pick: take it out",
}
LINE = {"goes_to": "teach", "file": "references/style.md", "line": "Be short."}
RULES = {f"{OUT}/rules.json": '[{"id": "B1"}]'}
STYLE = {f"{OUT}/references/style.md": "# Style\n\n  Be short.\n"}
# Each case: the rulings, the skill's files, what job.md says now, then the rows it lists after R2 and the rulings left.
TAKEN = {
    "a sentence a rule of the skill still holds stays, as a drop": (
        {"R1": SAID},
        RULES,
        "Name it.\n",
        [KEEP],
        {"R1": SAID | GONE},
    ),
    "a sentence a line of the skill still says stays, as a drop": (
        {"R1": LINE},
        STYLE,
        "Name it.\n",
        [KEEP],
        {"R1": LINE | GONE},
    ),
    "a sentence whose rule is gone goes": ({"R1": SAID | GONE}, STYLE, "Name it.\n", [], {}),
    "a sentence whose line is gone goes": ({"R1": LINE | GONE}, RULES, "Name it.\n", [], {}),
    "a sentence that was never written goes": ({"R1": {"goes_to": "check"}}, RULES, "Name it.\n", [], {}),
    "a sentence that shares its rule stays, and the rule is written again for the other": (
        {"R1": SAID, "R2": SAID},
        RULES,
        "Name it.\n",
        [KEEP],
        {"R2": {"goes_to": "check"}, "R1": SAID | GONE},
    ),
    "a sentence that shared its rule goes once the rule is written again": (
        {"R1": SAID | GONE, "R2": SAID},
        RULES,
        "Name it.\n",
        [],
        {"R2": SAID},
    ),
    "a sentence that shares its line stays, and the line is written again for the other": (
        {"R1": LINE, "R2": LINE},
        STYLE,
        "Name it.\n",
        [KEEP],
        {"R2": {"goes_to": "teach", "file": "references/style.md"}, "R1": LINE | GONE},
    ),
    "a sentence that came back is ruled anew": (
        {"R1": SAID | GONE},
        RULES,
        "Name it. Keep it short.\n",
        [KEEP],
        {},
    ),
}

# Each case: the files, the sources folder, the skill's folder, then the line printed. `{root}` is the case's folder.
STOPPED = {
    "the sources hold a file that isn't words": (
        {JOB: "Name it.\n", "sources/notes.pdf": "Keep it short.\n"},
        "sources",
        OUT,
        "{root}/sources holds notes.pdf; it takes only .md and .txt files, so take them out",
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
    "there is neither an old skill nor a word": (
        {},
        "sources",
        OUT,
        f"{{root}}/{OUT} holds no skill and {{root}}/sources no words; say there, in a .md file, what the skill is for",
    ),
    "a file of words isn't UTF-8 text": (
        {JOB: "Name it.\n", "sources/words.md": "Caf\udce9s close at 5.\n"},
        "sources",
        OUT,
        "{root}/sources/words.md isn't UTF-8 text",
    ),
    "a .md file of the old skill isn't UTF-8 text": (
        {f"{OUT}/SKILL.md": "Caf\udce9s close at 5.\n"},
        "sources",
        OUT,
        "the old skill's SKILL.md isn't UTF-8 text",
    ),
    "the rulings aren't JSON": (
        {JOB: "Name it.\n", "sources/rulings.json": ""},
        "sources",
        OUT,
        "{root}/sources/rulings.json isn't JSON; mend it: Expecting value: line 1 column 1 (char 0)",
    ),
    "the old scripts' rules aren't a list": (
        {JOB: "Name it.\n", "sources/old-rules.json": "{}"},
        "sources",
        OUT,
        "{root}/sources/old-rules.json doesn't hold a JSON list; mend it",
    ),
    "the folder was used for another skill": (
        {JOB: "Name it.\n", "sources/rulings.json": '{"skill": "made:bake-it"}'},
        "sources",
        OUT,
        "{root}/sources was used for made:bake-it, not made:name-it; give each skill a working folder of its own",
    ),
    "the folder never saw the skill": (
        {f"{OUT}/SKILL.md": "Old.\n", "sources/sentences.json": json.dumps([KEEP])},
        "sources",
        OUT,
        (
            f"{{root}}/{OUT} holds a skill {{root}}/sources neither copied nor wrote; use another folder or, if a run"
            f" died while writing it, delete {{root}}/{OUT}/SKILL.md and run again"
        ),
    ),
    "the rows that the rulings are for are gone": (
        {JOB: "Name it.\n", "sources/rulings.json": json.dumps({"R1": SAID})},
        "sources",
        OUT,
        (
            "{root}/sources/sentences.json, which says what each ruling is for, is gone; put it back, or delete"
            " rulings.json too"
        ),
    ),
    "the old skill's copy is gone": (
        {"sources/sentences.json": json.dumps([OLD_ROW]), "sources/rulings.json": json.dumps({"R1": SAID})},
        "sources",
        OUT,
        "{root}/sources/old, the copy of the old skill, is gone; put it back",
    ),
}


def write(root: Path, files: dict[str, str]) -> None:
    """Write a case's files under its folder; a lone surrogate in a text becomes a byte that isn't UTF-8."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8", errors="surrogateescape")


def tree(root: Path) -> dict[str, str]:
    """Read every file under a folder, by its path in it."""
    paths = [path for path in root.rglob("*") if path.is_file()]
    return {str(path.relative_to(root)): path.read_text("utf-8", errors="surrogateescape") for path in paths}


def left(rows: object, rulings: dict[str, object], units: object = (), sources: str = "sources") -> dict[str, str]:
    """Build the files a run leaves in the working folder, from what each holds."""
    held = {"old-units.json": units, "sentences.json": rows, "rulings.json": SKILL | rulings}
    return {f"{sources}/{name}": json.dumps(value, indent=2) + "\n" for name, value in held.items()}


def copied(files: dict[str, str], sources: str = "sources") -> dict[str, str]:
    """Build the old skill's copy, from a case's files."""
    return {f"{sources}/old{name.removeprefix(OUT)}": text for name, text in files.items() if name.startswith(OUT)}


def run(root: Path, sources: str = "sources", out: str = OUT) -> tuple[int, str]:
    """Run main() on a case's folders; gives the exit code and what it printed."""
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        code = list_rules.main([str(root / sources), str(root / out)])
    return code, printed.getvalue()


class TestMain(unittest.TestCase):
    """main() lists the rows into sentences.json and keeps their rulings, or says what stops it."""

    maxDiff = None

    def test_main_succeeds(self) -> None:
        """Each text becomes a row; the rulings kept are those of rows still listed; the counts are printed."""
        for name, (files, listed) in LISTED.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, PLUGIN | files)
                rows = [{"id": row, "source": source, "text": text} for row, source, text in listed]
                before = json.loads(files.get("sources/rulings.json", "{}"))
                kept = {row: before[row] for row, _, _ in listed if row in before}
                settings = {key: before[key] for key in before if key == "settings"}
                line = f"list-rules: {len(rows)} rows in {root}/sources/sentences.json, {len(kept)} already ruled\n"
                after = PLUGIN | files | copied(files) | left(rows, settings | kept)

                # Act
                result = run(root)

                # Assert
                self.assertEqual((result, tree(root)), ((0, line), after))

    def test_main_succeeds_with_old_scripts(self) -> None:
        """Each part of an old script is a unit its rules have to cover."""
        for name, ((script, text), parts) in UNITS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                files = OLD | {f"{OUT}/{script}": text}
                write(root, PLUGIN | files)
                units = [{"unit": script + part, "from": start, "to": end} for part, start, end in parts]
                rows = [OLD_ROW, {"id": "R2", "source": f"old:{script}", "text": f"The file {script}"}]
                line = f"list-rules: 2 rows in {root}/sources/sentences.json, 0 already ruled\n"
                after = PLUGIN | files | copied(files) | left(rows, {}, units)

                # Act
                result = run(root)

                # Assert
                self.assertEqual((result, tree(root)), ((0, line), after))

    def test_main_succeeds_with_a_second_run(self) -> None:
        """The first run's ruling stands, whatever was written since."""
        for name, (first, changed, rows) in AGAIN.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, PLUGIN | first)
                run(root)
                rulings = {"R1": {"goes_to": "teach", "line": "New."}}
                write(root, changed | {"sources/rulings.json": json.dumps(rulings)})
                line = f"list-rules: {len(rows)} rows in {root}/sources/sentences.json, 1 already ruled\n"
                after = PLUGIN | first | changed | copied(first) | left(rows, rulings)

                # Act
                result = run(root)

                # Assert
                self.assertEqual((result, tree(root)), ((0, line), after))

    def test_main_succeeds_with_a_sentence_taken_out(self) -> None:
        """A row whose words are gone stays until the skill no longer says it."""
        for name, (ruled, skill, words, rows, rulings) in TAKEN.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                named = {"id": "R2", "source": "job.md", "text": "Name it."}
                files = skill | {JOB: words, "sources/sentences.json": json.dumps([KEEP, named])}
                write(root, PLUGIN | files | {"sources/rulings.json": json.dumps(ruled)})
                listed = [named, *rows]
                count = f"{len(listed)} rows in {root}/sources/sentences.json, {len(rulings)} already ruled"

                # Act
                result = run(root)

                # Assert
                self.assertEqual(
                    (result, tree(root)), ((0, f"list-rules: {count}\n"), PLUGIN | files | left(listed, rulings))
                )

    def test_main_succeeds_with_files_left_out(self) -> None:
        """The old skill's tests and Python's own files are left out, and counted."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            root = Path(folder)
            files = {f"{OUT}/tests/go.md": "a", f"{OUT}/tests/e2e/job.md": "b", f"{OUT}/scripts/__pycache__/x.pyc": "c"}
            write(root, PLUGIN | OLD | files)
            lines = (
                f"list-rules: 1 rows in {root}/sources/sentences.json, 0 already ruled\n"
                "list-rules: left out 2 files in the old skill's tests/**\n"
                "list-rules: left out 1 files in the old skill's **/__pycache__/**\n"
            )

            # Act
            result = run(root)

            # Assert
            after = PLUGIN | OLD | files | copied(OLD | files) | left([OLD_ROW], {})
            self.assertEqual((result, tree(root)), ((0, lines), after))

    def test_main_succeeds_with_a_linked_folder(self) -> None:
        """A folder the old skill links to is listed, on the first run too."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            root = Path(folder)
            write(root, PLUGIN | OLD | {"shared/go.md": "Never mock.\n"})
            (root / OUT / "references").symlink_to(root / "shared")

            # Act
            result = run(root)

            # Assert
            line = f"list-rules: 2 rows in {root}/sources/sentences.json, 0 already ruled\n"
            rows = [OLD_ROW, {"id": "R2", "source": "old:references/go.md", "text": "Never mock."}]
            after = {"sources/old/SKILL.md": "Old.\n", "sources/old/references/go.md": "Never mock.\n"} | left(rows, {})
            self.assertEqual(
                (result, tree(root)), ((0, line), PLUGIN | OLD | {"shared/go.md": "Never mock.\n"} | after)
            )

    def test_main_succeeds_with_a_half_made_copy(self) -> None:
        """A copy an earlier run died over is made anew."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            root = Path(folder)
            write(root, PLUGIN | OLD | {"sources/.old/half.md": "Half.\n"})
            line = f"list-rules: 1 rows in {root}/sources/sentences.json, 0 already ruled\n"

            # Act
            result = run(root)

            # Assert
            after = PLUGIN | OLD | copied(OLD) | left([OLD_ROW], {})
            self.assertEqual((result, tree(root)), ((0, line), after))

    def test_main_succeeds_with_the_plugins_own_sources(self) -> None:
        """A working folder in the plugin's .sources is made, and kept out of git."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            root = Path(folder)
            own = "made/.sources/name-it"
            write(root, PLUGIN | OLD)
            line = f"list-rules: 1 rows in {root}/{own}/sentences.json, 0 already ruled\n"

            # Act
            result = run(root, own)

            # Assert
            after = {f"{own}/.gitignore": "*\n"} | copied(OLD, own) | left([OLD_ROW], {}, sources=own)
            self.assertEqual((result, tree(root)), ((0, line), PLUGIN | OLD | after))

    def test_main_fails_with_the_plugins_own_sources(self) -> None:
        """The owner's words are kept out of git even when the listing stops."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            root = Path(folder)
            own = "made/.sources/name-it"
            files = PLUGIN | {f"{own}/words.md": "Name it.\n", f"{own}/notes.pdf": "x"}
            write(root, files)
            line = f"list-rules: {root}/{own} holds notes.pdf; it takes only .md and .txt files, so take them out\n"

            # Act
            result = run(root, own)

            # Assert
            self.assertEqual((result, tree(root)), ((1, line), files | {f"{own}/.gitignore": "*\n"}))

    def test_main_fails(self) -> None:
        """When the listing stops, the line says why and nothing is written."""
        for name, (files, sources, out, line) in STOPPED.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, PLUGIN | files)
                told = f"list-rules: {line.format(root=root)}\n"

                # Act
                result = run(root, sources, out)

                # Assert
                self.assertEqual((result, tree(root)), ((1, told), PLUGIN | files))


if __name__ == "__main__":
    unittest.main()
