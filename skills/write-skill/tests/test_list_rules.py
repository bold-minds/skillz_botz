# Copyright 2026 Bold Minds
"""Unit tests for scripts/list_rules.py: each case's files in a fresh folder, then all main() prints and writes."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import list_rules

PLUGIN = {"made/.claude-plugin/plugin.json": '{"name": "made"}'}
OUT = "made/skills/name-it"  # the skill's folder
OWN = "made/.sources/name-it"  # the working folder a run uses when none is given
JOB = "sources/job.md"

type Files = dict[str, str]  # each file's text, by its path in a case's folder
type Row = dict[str, object]  # or any other JSON object


@dataclass
class Listed:
    """The files a listing starts from, beside the plugin's, then all it leaves and prints."""

    files: Files
    rows: list[Row]
    rulings: Row = field(default_factory=dict)  # those that still stand
    copied: Files = field(default_factory=dict)  # the old skill's copy, and any other file it adds beside its JSON
    units: list[Row] = field(default_factory=list)
    told: str = ""  # what is printed after the rows' count
    settings: Row = field(default_factory=dict)
    sources: str = "sources"
    links: Files = field(default_factory=dict)  # what each link in the files points to


@dataclass
class Stopped:
    """The files a listing stops at, beside the plugin's, then the line it prints; `{root}` is the case's folder."""

    files: Files
    line: str
    sources: str = "sources"
    out: str = OUT
    links: Files = field(default_factory=dict)
    left: Files = field(default_factory=dict)  # what it wrote before it stopped


def row(name: str, source: str, text: str, **also: object) -> Row:
    """Build a row."""
    return {"id": name, "source": source, "text": text} | also


def ran(rows: list[Row], rulings: dict[str, object]) -> Files:
    """Build what an earlier run left in the working folder."""
    return {"sources/sentences.json": json.dumps(rows), "sources/rulings.json": json.dumps(rulings)}


# Each case: what job.md holds, then the texts it is cut into, a row each.
CUT = {
    "a sentence ends at its full stop, whatever letter comes next": (
        "Name the branch. use the task's title.\n",
        ["Name the branch.", "use the task's title."],
    ),
    "a sentence doesn't end at an abbreviation": ("Use a type, e.g. Fix.\n", ["Use a type, e.g. Fix."]),
    "a # heading is one row, as written": ("# The job\n\nName it.\n", ["# The job", "Name it."]),
    "a code block is one row, as written": ("Run:\n```sh\ngit log\n```\n", ["Run:", "```sh\ngit log\n```"]),
    "an indented code block keeps its indent, so its comment is no heading": (
        "Run:\n\n    # send it\n    git push\n",
        ["Run:", "    # send it\n    git push"],
    ),
    "a table line that holds a word is one row, as written": (
        "| Type | For |\n|---|---|\n| fix | a bug |\n",
        ["| Type | For |", "| fix | a bug |"],
    ),
    "each frontmatter line is its own row": (
        "---\nname: name-branch\ndescription: Name a branch.\n---\nBody.\n",
        ["name: name-branch", "description: Name a branch.", "Body."],
    ),
    "the frontmatter's hooks and the lines under them give no row": (
        "---\nmodel: haiku\nhooks:\n  Stop:\n    - once: true\neffort: low\n---\n",
        ["model: haiku", "effort: low"],
    ),
    "a line that starts like an HTML tag is prose": (
        "<summary>\nNever add a greeting. Always sign off.\n",
        ["<summary> Never add a greeting.", "Always sign off."],
    ),
}

OLD = {f"{OUT}/SKILL.md": "Old.\n"}
OLD_COPY = {"sources/old/SKILL.md": "Old.\n"}
OLD_ROW = row("R1", "old:SKILL.md", "Old.")
# Each case: a first listing.
FIRST = {
    "the owner's files come in name order": Listed(
        {"sources/words.md": "Second.\n", JOB: "First.\n"},
        [row("R1", "job.md", "First."), row("R2", "words.md", "Second.")],
    ),
    "the owner's words may be in .txt files": Listed(
        {"sources/words.txt": "Name it.\n"}, [row("R1", "words.txt", "Name it.")]
    ),
    "the dropped rows an earlier run wrote down aren't words": Listed(
        {JOB: "Name it.\n", "sources/dropped.md": "# Dropped\n"}, [row("R1", "job.md", "Name it.")]
    ),
    "an old skill needs no words beside it": Listed(OLD, [OLD_ROW], copied=OLD_COPY),
    "the old skill's .md files follow the owner's words": Listed(
        OLD | {JOB: "New.\n"}, [row("R1", "job.md", "New."), row("R2", "old:SKILL.md", "Old.")], copied=OLD_COPY
    ),
    "any other file of the old skill is one row, naming it": Listed(
        {f"{OUT}/logo.svg": "<svg/>\n"},
        [row("R1", "old:logo.svg", "The file logo.svg")],
        copied={"sources/old/logo.svg": "<svg/>\n"},
    ),
    "a hidden file of the old skill is listed": Listed(
        {f"{OUT}/.notes.md": "Be brief.\n"},
        [row("R1", "old:.notes.md", "Be brief.")],
        copied={"sources/old/.notes.md": "Be brief.\n"},
    ),
    "a folder the old skill links to is listed": Listed(
        {"shared/go.md": "Never mock.\n"} | OLD,
        [OLD_ROW, row("R2", "old:references/go.md", "Never mock.")],
        copied=OLD_COPY | {"sources/old/references/go.md": "Never mock.\n"},
        links={f"{OUT}/references": "shared"},
    ),
    "the old skill's test data is left out, wherever it is, and counted": Listed(
        OLD | {f"{OUT}/tests/go.md": "a", f"{OUT}/references/tests/one/job.md": "b"},
        [OLD_ROW],
        copied=OLD_COPY | {"sources/old/tests/go.md": "a", "sources/old/references/tests/one/job.md": "b"},
        told="list-rules: left out 2 of the old skill's files, in **/tests/**\n",
    ),
    "Python's own files are left out, and counted": Listed(
        OLD | {f"{OUT}/scripts/__pycache__/x.pyc": "c"},
        [OLD_ROW],
        copied=OLD_COPY | {"sources/old/scripts/__pycache__/x.pyc": "c"},
        told="list-rules: left out 1 of the old skill's files, in **/__pycache__/**\n",
    ),
    "a working folder in the plugin's .sources is kept out of git": Listed(
        OLD, [OLD_ROW], copied={f"{OWN}/.gitignore": "*\n", f"{OWN}/old/SKILL.md": "Old.\n"}, sources=OWN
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

KEEP, NAME = row("R1", "job.md", "Keep it short."), row("R2", "job.md", "Name it.")
WRITTEN = {f"{OUT}/SKILL.md": "New.\n"}  # what a run wrote, or half of it
TAUGHT = {"goes_to": "teach", "line": "New."}
DROPPED = {"goes_to": "drop", "reason": "r", "question": "Q. Pick: a"}
AGAIN = WRITTEN | OLD_COPY | ran([OLD_ROW], {"R1": TAUGHT})  # an old skill, rewritten once
PRICED = {"unit": "scripts/check_menu.py:prices", "line": 16, "rule": "every dish has a price", "reads": "output"}
# Each case: a later listing.
LATER = {
    "the old skill is listed from its copy, not from what was written over it": Listed(
        AGAIN, [OLD_ROW], {"R1": TAUGHT}
    ),
    "a skill written from words alone is no old skill": Listed(
        WRITTEN | {JOB: "Keep it short.\n"} | ran([KEEP], {"R1": TAUGHT}), [KEEP], {"R1": TAUGHT}
    ),
    "a new skill that a run died over is no old skill": Listed(
        WRITTEN | {JOB: "Keep it short.\n"} | ran([KEEP], {"R1": {"goes_to": "teach"}}),
        [KEEP],
        {"R1": {"goes_to": "teach"}},
    ),
    "an old skill that comes before any row is ruled is copied": Listed(
        OLD | {JOB: "Keep it short.\n"} | ran([KEEP], {"skill": "made:name-it"}),
        [KEEP, row("R2", "old:SKILL.md", "Old.")],
        copied=OLD_COPY,
    ),
    "an old skill copied before is not copied again, though its rulings are gone": Listed(
        WRITTEN | OLD_COPY | ran([OLD_ROW], {}), [OLD_ROW]
    ),
    "a row keeps its id, and a new one before it gets the next": Listed(
        {JOB: "Name it. Keep it short.\n"} | ran([KEEP], {}), [NAME, KEEP]
    ),
    "a ruling with no row goes": Listed(
        {JOB: "Keep it short.\n"} | ran([KEEP], {"R1": TAUGHT, "R2": {"goes_to": "drop"}}), [KEEP], {"R1": TAUGHT}
    ),
    "a row the owner put back loses the question it was dropped with": Listed(
        {JOB: "Keep it short.\n"} | ran([KEEP], {"R1": {"goes_to": "teach", "reason": "r", "question": "Q. Pick: a"}}),
        [KEEP],
        {"R1": {"goes_to": "teach", "reason": "r"}},
    ),
    "a kept row's and a dropped row's question stand": Listed(
        {JOB: "Name it. Keep it short.\n"}
        | ran([NAME, KEEP], {"R2": {"goes_to": "teach", "question": "Q. Pick: a"}, "R1": DROPPED}),
        [NAME, KEEP],
        {"R2": {"goes_to": "teach", "question": "Q. Pick: a"}, "R1": DROPPED},
    ),
    "the settings are kept beside the rulings": Listed(
        {JOB: "Keep it short.\n"} | ran([KEEP], {"settings": {"model": "haiku", "effort": "low"}}),
        [KEEP],
        settings={"settings": {"model": "haiku", "effort": "low"}},
    ),
    "each rule of an old script gets a row": Listed(
        AGAIN | {"sources/old-rules.json": json.dumps([PRICED])},
        [
            OLD_ROW,
            row("R2", "old:scripts/check_menu.py:prices", "every dish has a price", line=16, reads="output"),
        ],
        {"R1": TAUGHT},
    ),
    "a part of an old script that holds no rule gets no row": Listed(
        AGAIN | {"sources/old-rules.json": '[{"unit": "scripts/check_menu.py:", "line": 1, "none": "only runs it"}]'},
        [OLD_ROW],
        {"R1": TAUGHT},
    ),
}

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
    "a rule shared with a sentence taken out is written again for the other": (
        {"R1": SAID, "R2": SAID},
        RULES,
        "Name it.\n",
        [KEEP],
        {"R2": {"goes_to": "check"}, "R1": SAID | GONE},
    ),
    "a line shared with a sentence taken out is written again for the other": (
        {"R1": LINE, "R2": LINE},
        STYLE,
        "Name it.\n",
        [KEEP],
        {"R2": {"goes_to": "teach", "file": "references/style.md"}, "R1": LINE | GONE},
    ),
    "a sentence that shared its rule goes once the rule is written again": (
        {"R1": SAID | GONE, "R2": SAID},
        RULES,
        "Name it.\n",
        [],
        {"R2": SAID},
    ),
    "a sentence that came back is ruled anew": (
        {"R1": SAID | GONE},
        RULES,
        "Name it. Keep it short.\n",
        [KEEP],
        {},
    ),
}

LISTED = (
    {
        name: Listed({JOB: words}, [row(f"R{n}", "job.md", text) for n, text in enumerate(texts, 1)])
        for name, (words, texts) in CUT.items()
    }
    | FIRST
    | {
        name: Listed(
            OLD | {f"{OUT}/{script}": text},
            [OLD_ROW, row("R2", f"old:{script}", f"The file {script}")],
            copied=OLD_COPY | {f"sources/old/{script}": text},
            units=[{"unit": script + part, "from": start, "to": end} for part, start, end in parts],
        )
        for name, ((script, text), parts) in UNITS.items()
    }
    | LATER
    | {
        name: Listed(skill | {JOB: words} | ran([KEEP, NAME], ruled), [NAME, *rows], rulings)
        for name, (ruled, skill, words, rows, rulings) in TAKEN.items()
    }
)

NAMED = {JOB: "Name it.\n"}
STOPPED = {
    "the sources hold a file that isn't words": Stopped(
        NAMED | {"sources/notes.pdf": "Keep it short.\n"},
        "{root}/sources holds notes.pdf; it takes only .md and .txt files, so take them out",
    ),
    "a working folder in the plugin's .sources is kept out of git before the listing stops": Stopped(
        {f"{OWN}/words.md": "Name it.\n", f"{OWN}/notes.pdf": "x"},
        f"{{root}}/{OWN} holds notes.pdf; it takes only .md and .txt files, so take them out",
        sources=OWN,
        left={f"{OWN}/.gitignore": "*\n"},
    ),
    "the sources sit inside the skill's folder": Stopped(
        {f"{OUT}/sources/job.md": "Name it.\n"},
        f"{{root}}/{OUT}/sources is inside {{root}}/{OUT}; keep the sources outside the skill's folder",
        sources=f"{OUT}/sources",
    ),
    "the skill's folder isn't named action-object, so nothing is made for it": Stopped(
        {},
        "{root}/made/skills/namer isn't named action-object, two lowercase words and a hyphen; rename it",
        sources="made/.sources/namer",
        out="made/skills/namer",
    ),
    "the skill's folder isn't in a skills folder": Stopped(
        NAMED,
        "{root}/made/x/name-it isn't in a plugin's skills folder, where its hook is found; give <plugin>/skills/<name>",
        out="made/x/name-it",
    ),
    "the skills folder isn't in a plugin": Stopped(
        NAMED,
        "{root}/skills/name-it isn't in a plugin's skills folder, where its hook is found; give <plugin>/skills/<name>",
        out="skills/name-it",
    ),
    "there is neither an old skill nor a word": Stopped(
        {},
        f"{{root}}/{OUT} holds no skill and {{root}}/sources no words; say there, in a .md file, what the skill is for",
    ),
    "a file of words isn't UTF-8 text": Stopped(
        NAMED | {"sources/words.md": "Caf\udce9s close at 5.\n"}, "{root}/sources/words.md isn't UTF-8 text"
    ),
    "a .md file of the old skill isn't UTF-8 text": Stopped(
        {f"{OUT}/SKILL.md": "Caf\udce9s close at 5.\n"}, "the old skill's SKILL.md isn't UTF-8 text"
    ),
    "the old skill can't be copied whole": Stopped(
        OLD,
        (
            f"[('{{root}}/{OUT}/gone.md', '{{root}}/sources/old/gone.md',"
            f" \"[Errno 2] No such file or directory: '{{root}}/{OUT}/gone.md'\")]"
        ),
        links={f"{OUT}/gone.md": "nowhere.md"},
    ),
    "the rulings aren't JSON": Stopped(
        NAMED | {"sources/rulings.json": ""},
        "{root}/sources/rulings.json isn't JSON; mend it: Expecting value: line 1 column 1 (char 0)",
    ),
    "the old scripts' rules aren't a list": Stopped(
        NAMED | {"sources/old-rules.json": "{}"},
        "{root}/sources/old-rules.json doesn't hold a JSON list; mend it",
    ),
    "the folder was used for another skill": Stopped(
        NAMED | {"sources/rulings.json": '{"skill": "made:bake-it"}'},
        "{root}/sources was used for made:bake-it, not made:name-it; give each skill a working folder of its own",
    ),
    "the rows that the rulings are for are gone": Stopped(
        NAMED | {"sources/rulings.json": json.dumps({"R1": SAID})},
        (
            "{root}/sources/sentences.json, which says what each ruling is for, is gone; put it back, or delete"
            " rulings.json too"
        ),
    ),
    "the old skill's copy is gone": Stopped(
        ran([OLD_ROW], {"R1": SAID}), "{root}/sources/old, the copy of the old skill, is gone; put it back"
    ),
}


def write(root: Path, files: Files, links: Files) -> None:
    """Write a case's files and links under its folder; a lone surrogate in a text becomes a byte that isn't UTF-8."""
    for name, text in (PLUGIN | files).items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8", errors="surrogateescape")
    for name, target in links.items():
        (root / name).symlink_to(root / target)


def run(root: Path, sources: str, out: str = OUT) -> tuple[int, str, Files]:
    """Run main() on a case's folders; gives the exit code, what it printed, and every file there is after."""
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        code = list_rules.main([str(root / sources), str(root / out)])
    paths = [path for path in root.rglob("*") if path.is_file()]
    files = {str(path.relative_to(root)): path.read_text("utf-8", errors="surrogateescape") for path in paths}
    return code, printed.getvalue(), files


class TestMain(unittest.TestCase):
    """main() lists the rows into sentences.json and keeps their rulings, or says what stops it."""

    maxDiff = None

    def test_main_succeeds(self) -> None:
        """Each text becomes a row, the rulings of the rows still listed stand, and the counts are printed."""
        for name, case in LISTED.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, case.files, case.links)
                held = {
                    "old-units.json": case.units,
                    "sentences.json": case.rows,
                    "rulings.json": {"skill": "made:name-it"} | case.settings | case.rulings,
                }
                left = {f"{case.sources}/{name}": json.dumps(value, indent=2) + "\n" for name, value in held.items()}
                count = f"{len(case.rows)} rows in {root}/{case.sources}/sentences.json, {len(case.rulings)}"

                # Act
                result = run(root, case.sources)

                # Assert
                told = f"list-rules: {count} already ruled\n{case.told}"
                self.assertEqual(result, (0, told, PLUGIN | case.files | case.copied | left))

    def test_main_fails(self) -> None:
        """When the listing stops, the line says why, and no row, ruling or copy is written."""
        for name, case in STOPPED.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, case.files, case.links)

                # Act
                result = run(root, case.sources, case.out)

                # Assert
                told = f"list-rules: {case.line.format(root=root)}\n"
                self.assertEqual(result, (1, told, PLUGIN | case.files | case.left))


if __name__ == "__main__":
    unittest.main()
