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
TEXTS = ("Name a git branch for a task.", "I wrote this on a Tuesday.")
ROWS = {
    "sources/sentences.json": json.dumps([
        {"id": f"R{n}", "source": "words.md", "text": text} for n, text in enumerate(TEXTS, 1)
    ])
}
R1, R2 = (f"R{n} {json.dumps(text)}" for n, text in enumerate(TEXTS, 1))  # each row's name in a line
OUT = ["--written", "{root}/out"]  # the command line's flags that check the written skill too

STEP = "1. Name a git branch for the task."  # the line of the new SKILL.md that says R1
SKILL_MD = {"out/SKILL.md": f"---\nname: name-branch\n---\n\n{STEP}\n"}
TEACH = {"goes_to": "teach", "line": STEP}
DROP = {"goes_to": "drop", "question": "Dropped the Tuesday sentence: it isn't about the work. Pick: leave it out"}


def rulings(first: object, second: object) -> dict[str, str]:
    """Build the rulings file from R1's ruling and R2's.

    Returns:
        The file, by its path in a case's folder.

    """
    return {"sources/rulings.json": json.dumps({"R1": first, "R2": second})}


# Each case: the command line's flags, then the files beside the rows.
PASSES = {
    "every row has a ruling, the dropped one with a question": ([], rulings(TEACH, DROP)),
    "written: SKILL.md holds the teach row's line": (OUT, rulings(TEACH, DROP) | SKILL_MD),
}

# Each case: the flags, the files beside the rows, then the broken rule and where it broke.
BREAKS = {
    "S1: the rulings file isn't there": ([], {}, "S1", "{root}/sources/rulings.json"),
    "S2: a row has no ruling": ([], rulings(TEACH, None), "S2", R2),
    "S3: a dropped row has no question": ([], rulings(TEACH, {"goes_to": "drop"}), "S3", R2),
    "W1: SKILL.md isn't there": (OUT, rulings(TEACH, DROP), "W1", "{root}/out/SKILL.md"),
    "W2: SKILL.md doesn't hold the teach row's line": (
        OUT,
        rulings(TEACH | {"line": "1. Name the branch."}, DROP) | SKILL_MD,
        "W2",
        R1,
    ),
}


def write(root: Path, files: dict[str, str]) -> None:
    """Write a case's files under its folder."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")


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
        """A broken rule prints its id, where it broke, what it says and its fix, then the count."""
        for name, (flags, files, rule, place) in BREAKS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, ROWS | files)
                line = f"{rule} {place.format(root=root)}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}\n"
                printed = io.StringIO()

                # Act
                with contextlib.redirect_stdout(printed):
                    code = check_sort.main([str(root / "sources"), *(flag.format(root=root) for flag in flags)])

                # Assert
                self.assertEqual((code, printed.getvalue()), (1, f"{line}FAILS: 1\n"))


if __name__ == "__main__":
    unittest.main()
