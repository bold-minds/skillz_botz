# Copyright 2026 Bold Minds
"""Unit tests for scripts/check_sort.py: each case's files in a fresh folder, then all main() prints."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

import check_sort  # ruff: ignore[module-import-not-at-top-of-file]: needs the path set above

RULES = {rule["id"]: rule for rule in json.loads((SKILL / "rules.json").read_text(encoding="utf-8"))}

# The rows every case starts from, as the listing step leaves them.
TEXTS = ("Name a git branch for a task.", 'Blocked says "none".', "A code block,\nas one row.")
ROWS = {
    "sources/sentences.json": json.dumps([
        {"id": f"R{n}", "source": "words.md", "text": text} for n, text in enumerate(TEXTS, 1)
    ])
}
R1, R2, R3 = (f"R{n} {json.dumps(text)}" for n, text in enumerate(TEXTS, 1))  # each row's name in a line
RULINGS, SKILL_MD = "{root}/sources/rulings.json", "{root}/out/SKILL.md"
OUT = ["--written", "{root}/out"]  # the command line's flags that check the written skill too

QUESTION = "Dropped the code block: the new skill has no use for it. Pick: leave it out"
TEACH, CHECK, DROP = {"goes_to": "teach"}, {"goes_to": "check"}, {"goes_to": "drop", "question": QUESTION}
STEP = "1. Name a git branch for the task."  # the line of the new SKILL.md that says R1
WRITTEN = {"out/SKILL.md": f"---\nname: name-branch\n---\n\n   {STEP}\n\n2. Run the check.\n"}


def rulings(*by_row: object) -> dict[str, str]:
    """Build the rulings file from a ruling for R1, R2 and so on.

    Returns:
        The file, by its path in a case's folder.

    """
    return {"sources/rulings.json": json.dumps({f"R{n}": ruling for n, ruling in enumerate(by_row, 1)})}


def taught(line: object) -> dict[str, str]:
    """Build the rulings file with R1 taught by a line.

    Returns:
        The file, by its path in a case's folder.

    """
    return rulings(TEACH | {"line": line}, CHECK, DROP)


def dropped(question: object) -> dict[str, str]:
    """Build the rulings file with R3 dropped with a question.

    Returns:
        The file, by its path in a case's folder.

    """
    return rulings(TEACH, CHECK, {"goes_to": "drop", "question": question})


# Each case: the command line's flags, then the files beside the rows.
PASSES = {
    "every row is ruled, the dropped one with a question; no line or SKILL.md is needed yet": (
        [],
        rulings(TEACH, CHECK, DROP),
    ),
    "written: SKILL.md holds the teach row's line, whatever the space around it": (
        OUT,
        taught(f"{STEP}  ") | WRITTEN,
    ),
    "written: with no teach row, SKILL.md only has to be there": (OUT, rulings(CHECK, CHECK, DROP) | WRITTEN),
}

# Each case: the flags, the files beside the rows, then each line's rule and where it broke, in order.
BREAKS = {
    "the rulings file isn't there": ([], {}, [("S1", RULINGS)]),
    "the rulings file isn't JSON": ([], {"sources/rulings.json": '{"R1": '}, [("S1", RULINGS)]),
    "the rulings file isn't text": ([], {"sources/rulings.json": "\udcff"}, [("S1", RULINGS)]),
    "the rulings file is a list": ([], {"sources/rulings.json": '[{"goes_to": "teach"}]'}, [("S1", RULINGS)]),
    "written: the rulings file isn't JSON, so nothing else is checked": (
        OUT,
        {"sources/rulings.json": "{"},
        [("S1", RULINGS)],
    ),
    "a row has no ruling": ([], rulings(TEACH), [("S2", R2), ("S2", R3)]),
    "a ruling isn't an object": ([], rulings(TEACH, "check", DROP), [("S2", R2)]),
    "a ruling isn't made yet": ([], rulings(TEACH, {"goes_to": ""}, DROP), [("S2", R2)]),
    "a ruling has no goes_to": ([], rulings(TEACH, {}, DROP), [("S2", R2)]),
    "a ruling goes somewhere else": ([], rulings(TEACH, {"goes_to": "keep"}, DROP), [("S2", R2)]),
    "a ruling's goes_to isn't text": ([], rulings(TEACH, {"goes_to": ["check"]}, DROP), [("S2", R2)]),
    "a drop has no question": ([], rulings(TEACH, CHECK, {"goes_to": "drop"}), [("S3", R3)]),
    "a drop's question has no pick": ([], dropped("Dropped the code block."), [("S3", R3)]),
    "a drop's question has nothing before the pick": ([], dropped(" Pick: leave it out"), [("S3", R3)]),
    "a drop's question has nothing after the pick": ([], dropped("Dropped it. Pick: "), [("S3", R3)]),
    "a drop's question writes pick small": ([], dropped("Dropped it. pick: leave it out"), [("S3", R3)]),
    "a drop's question has no colon after Pick": ([], dropped("Dropped it. Pick leave it out"), [("S3", R3)]),
    "a drop's question has a line before it": ([], dropped(f"Dropped it.\n{QUESTION}"), [("S3", R3)]),
    "a drop's question has a line after it": ([], dropped(f"{QUESTION}\nOr keep it."), [("S3", R3)]),
    "a drop's question isn't text": ([], dropped([QUESTION]), [("S3", R3)]),
    "every broken row gets its line, in the rows' order": (
        [],
        rulings({}, CHECK, {"goes_to": "drop"}),
        [("S2", R1), ("S3", R3)],
    ),
    "written: SKILL.md isn't there": (OUT, taught(STEP), [("W1", SKILL_MD)]),
    "written: SKILL.md isn't text": (OUT, taught(STEP) | {"out/SKILL.md": "\udcff"}, [("W1", SKILL_MD)]),
    "written: SKILL.md is empty": (OUT, taught(STEP) | {"out/SKILL.md": ""}, [("W2", R1)]),
    "written: SKILL.md isn't there and a row lost its ruling": (
        OUT,
        rulings(TEACH, CHECK),
        [("W1", SKILL_MD), ("S2", R3)],
    ),
    "written: a row lost its ruling since the sort": (OUT, rulings(CHECK, CHECK) | WRITTEN, [("S2", R3)]),
    "written: a drop lost its question since the sort": (
        OUT,
        rulings(CHECK, CHECK, {"goes_to": "drop"}) | WRITTEN,
        [("S3", R3)],
    ),
    "written: a teach ruling has no line": (OUT, rulings(TEACH, CHECK, DROP) | WRITTEN, [("W2", R1)]),
    "written: a teach ruling's line isn't in SKILL.md": (
        OUT,
        taught("1. Name the branch.") | WRITTEN,
        [("W2", R1)],
    ),
    "written: a teach ruling's line is only part of a line": (
        OUT,
        taught("Name a git branch") | WRITTEN,
        [("W2", R1)],
    ),
    "written: a teach ruling's line is blank, as some of SKILL.md's are": (
        OUT,
        taught(" ") | WRITTEN,
        [("W2", R1)],
    ),
    "written: a teach ruling's line isn't text": (OUT, taught([STEP]) | WRITTEN, [("W2", R1)]),
}


def write(root: Path, files: dict[str, str]) -> None:
    """Write a case's files under its folder; a lone surrogate in a text becomes a byte that isn't UTF-8."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8", errors="surrogateescape")


class TestMain(unittest.TestCase):
    """main() prints a line per broken rule, then the count."""

    def test_main_succeeds(self) -> None:
        """Rulings and a written skill that break no rule print the zero count."""
        for name, (flags, files) in PASSES.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, ROWS | files)
                printed = io.StringIO()

                # Act
                with contextlib.redirect_stdout(printed):
                    code = check_sort.main([str(root / "sources"), *(flag.format(root=root) for flag in flags)])

                # Assert
                self.assertEqual((code, printed.getvalue()), (0, "FAILS: 0\n"))

    def test_main_fails(self) -> None:
        """Each broken rule prints its id, where it broke, what it says and its fix, then the count."""
        for name, (flags, files, broken) in BREAKS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, ROWS | files)
                lines = [
                    f"{rule} {place.format(root=root)}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}\n"
                    for rule, place in broken
                ]
                printed = io.StringIO()

                # Act
                with contextlib.redirect_stdout(printed):
                    code = check_sort.main([str(root / "sources"), *(flag.format(root=root) for flag in flags)])

                # Assert
                self.assertEqual((code, printed.getvalue()), (1, "".join(lines) + f"FAILS: {len(lines)}\n"))


if __name__ == "__main__":
    unittest.main()
