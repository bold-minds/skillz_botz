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

# The rows every case starts from, as the listing step leaves them: a sentence to keep, then one to drop.
TEXTS = ("Name a git branch for a task.", "I wrote this on a Tuesday.")


def rows(*texts: str) -> dict[str, str]:
    """Build the sentences file, by its path in a case's folder, from each row's text."""
    listed = [{"id": f"R{n}", "source": "words.md", "text": text} for n, text in enumerate(texts, 1)]
    return {"sources/sentences.json": json.dumps(listed)}


ROWS = rows(*TEXTS)
R1, R2 = (f"R{n} {json.dumps(text)}" for n, text in enumerate(TEXTS, 1))  # a row's name in a line
OUT = ["--written", "{root}/name-branch"]  # the command line's flags that check the written skill too
SKILL_MD = "{root}/name-branch/SKILL.md"
FRONT = "name: name-branch\ndescription: Name a git branch for a task."
HEADINGS = ("# Name branch", "## In", "## Out", "## Think", "## Act")


FIRST = "1. Check the task against `## In`."  # Act's first step


def skill_md(
    step: str,
    front: str = FRONT,
    headings: tuple[str, ...] = HEADINGS,
    think: str = "- Which type fits the task?",
    first: str = FIRST,
) -> dict[str, str]:
    """Build a written SKILL.md, by its path in a case's folder: frontmatter, headings, Think, then Act's steps."""
    body = "\n".join(headings).replace("## Think", f"## Think\n{think}")
    return {"name-branch/SKILL.md": f"---\n{front}\n---\n\n{body}\n{first}\n{step}\n"}


STEP = "2. Name a git branch for the task."  # the line of the new SKILL.md that says R1
WRITTEN = skill_md(STEP) | {"name-branch/rules.json": '[{"id": "B1"}]'}
TEACH = {"goes_to": "teach", "line": STEP}
ASKED = "Dropped the Tuesday sentence: it isn't about the work. Pick: leave it out"
DROP = {"goes_to": "drop", "question": ASKED}
QUESTION = f"Q1: {ASKED}\n"  # what a passing check prints for the row that asks
# A reference that says R1, the ruling that names it, and the SKILL.md whose step loads it.
RULE = "Name the branch `<type>/<slug>`."
REFERENCE = {"name-branch/references/git.md": f"# Git\n\n{RULE}\n"}
REFERRED = {"goes_to": "teach", "file": "references/git.md", "line": RULE}
LOADED = skill_md("2. Run `cat ${CLAUDE_SKILL_DIR}/references/git.md` and follow every rule it prints.")


def rulings(*by_row: object) -> dict[str, str]:
    """Build the rulings file, by its path in a case's folder, from a ruling for R1, R2 and so on."""
    return {"sources/rulings.json": json.dumps({f"R{n}": ruling for n, ruling in enumerate(by_row, 1)})}


# Each case: the command line's flags, then the files beside the rows.
PASSES = {
    "every row has a ruling, and the dropped row's question prints": ([], rulings(TEACH, DROP)),
    "a kept row's question, for the part left out, prints too": ([], rulings(TEACH | {"question": ASKED}, TEACH)),
    "a dropped heading needs no question": (
        [],
        rows(*TEXTS, "## Act") | rulings(TEACH, DROP, {"goes_to": "drop"}),
    ),
    "written: SKILL.md holds the teach row's line": (OUT, rulings(TEACH, DROP) | WRITTEN),
    "written: a heading inside code, fenced or indented, doesn't count": (
        OUT,
        rulings(TEACH, DROP) | skill_md(f"{STEP}\n```\n## In\n```\n\n        # a comment"),
    ),
    "written: a SKILL.md may have no Think section": (
        OUT,
        rulings(TEACH, DROP) | skill_md(STEP, headings=("# Name branch", "## In", "## Out", "## Act")),
    ),
    "written: a name in quotes is still the folder's name": (
        OUT,
        rulings(TEACH, DROP) | skill_md(STEP, front=FRONT.replace("name-branch", '"name-branch"')),
    ),
    "written: the reference a ruling names holds the teach row's line, and SKILL.md names the reference": (
        OUT,
        rulings(REFERRED, DROP) | REFERENCE | LOADED,
    ),
    "written: rules.json holds the check row's rule": (
        OUT,
        rulings({"goes_to": "check", "rule": "B1"}, DROP) | WRITTEN,
    ),
}

# Each case: the flags, the files beside the rows, then the broken rule and where it broke.
BREAKS = {
    "S1: sentences.json isn't JSON": (
        [],
        rulings(TEACH, DROP) | {"sources/sentences.json": "["},
        "S1",
        "{root}/sources/sentences.json",
    ),
    "S1: rulings.json isn't there": ([], {}, "S1", "{root}/sources/rulings.json"),
    "S2: a row has no ruling": ([], rulings(TEACH, None), "S2", R2),
    "S3: a dropped row has no question": ([], rulings(TEACH, {"goes_to": "drop"}), "S3", R2),
    "S3: a kept row's question has no pick": ([], rulings(TEACH | {"question": "Dropped the push."}, DROP), "S3", R1),
    "W1: SKILL.md isn't there": (OUT, rulings(TEACH, DROP), "W1", SKILL_MD),
    "W2: SKILL.md doesn't hold the teach row's line": (
        OUT,
        rulings(TEACH | {"line": "2. Name the branch."}, DROP) | WRITTEN,
        "W2",
        R1,
    ),
    "W2: the reference a ruling names doesn't hold the teach row's line": (
        OUT,
        rulings(REFERRED | {"line": "Name the branch."}, DROP) | REFERENCE | LOADED,
        "W2",
        R1,
    ),
    "W4: SKILL.md doesn't name the reference a ruling names": (
        OUT,
        rulings(REFERRED, DROP) | REFERENCE | WRITTEN,
        "W4",
        "references/git.md",
    ),
    "W3: rules.json doesn't hold the check row's rule": (
        OUT,
        rulings({"goes_to": "check", "rule": "B2"}, DROP) | WRITTEN,
        "W3",
        R1,
    ),
    "W5: SKILL.md's name isn't its folder's name": (
        OUT,
        rulings(TEACH, DROP) | skill_md(STEP, front=FRONT.replace("name-branch", "branch-name")),
        "W5",
        SKILL_MD,
    ),
    "W6: there is no title": (OUT, rulings(TEACH, DROP) | skill_md(STEP, headings=HEADINGS[1:]), "W6", SKILL_MD),
    "W6: a section stands where the title goes": (
        OUT,
        rulings(TEACH, DROP) | skill_md(STEP, headings=("## Purpose", *HEADINGS[1:])),
        "W6",
        SKILL_MD,
    ),
    "W6: a section comes twice": (
        OUT,
        rulings(TEACH, DROP) | skill_md(STEP, headings=(*HEADINGS, "## Act")),
        "W6",
        SKILL_MD,
    ),
    "W6: a section is missing": (
        OUT,
        rulings(TEACH, DROP) | skill_md(STEP, headings=("# Name branch", "## In", "## Think", "## Act")),
        "W6",
        SKILL_MD,
    ),
    "W6: the sections are out of order": (
        OUT,
        rulings(TEACH, DROP) | skill_md(STEP, headings=("# Name branch", "## In", "## Think", "## Out", "## Act")),
        "W6",
        SKILL_MD,
    ),
    "W6: there is a fifth section": (
        OUT,
        rulings(TEACH, DROP) | skill_md(STEP, headings=(*HEADINGS[:-1], "## Notes", "## Act")),
        "W6",
        SKILL_MD,
    ),
    "W7: the description is in the body, not the frontmatter": (
        OUT,
        rulings(TEACH, DROP) | skill_md(f"{STEP}\ndescription: Name a git branch.", front="name: name-branch"),
        "W7",
        SKILL_MD,
    ),
    "W8: Think holds no question": (OUT, rulings(TEACH, DROP) | skill_md(STEP, think=""), "W8", SKILL_MD),
    "W8: a later line of Think isn't a question": (
        OUT,
        rulings(TEACH, DROP) | skill_md(STEP, think="- Which type fits the task?\n- Pick the type that fits."),
        "W8",
        SKILL_MD,
    ),
    "W9: Act's first step doesn't name In": (
        OUT,
        rulings(TEACH, DROP) | skill_md(STEP, first="1. Read the task."),
        "W9",
        SKILL_MD,
    ),
}


def write(root: Path, files: dict[str, str]) -> None:
    """Write a case's files under its folder."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")


class TestMain(unittest.TestCase):
    """main() prints a line per broken rule, or the questions, then the count."""

    def test_main_succeeds(self) -> None:
        """Rulings and a written skill that break no rule print the questions and the zero count."""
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
                self.assertEqual((code, printed.getvalue()), (0, f"{QUESTION}FAILS: 0\n"))

    def test_main_fails(self) -> None:
        """A broken rule prints its id, where it broke, what it says and its fix, then the count; no question."""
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
