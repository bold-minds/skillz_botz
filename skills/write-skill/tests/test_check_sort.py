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


def rows(*texts: str, **also: str) -> dict[str, str]:
    """Build the sentences file, by its path in a case's folder, from each row's text and what `also` they hold."""
    listed = [{"id": f"R{n}", "source": "words.md", "text": text} | also for n, text in enumerate(texts, 1)]
    return {"sources/sentences.json": json.dumps(listed)}


ROWS = rows(*TEXTS)
R1, R2 = (f"R{n} {json.dumps(text)}" for n, text in enumerate(TEXTS, 1))  # a row's name in a line
FOLDER = "made/skills/name-branch"  # the skill's, in its plugin
OUT = ["--written", f"{{root}}/{FOLDER}"]  # the command line's flags that check the written skill too
SKILL_MD = f"{{root}}/{FOLDER}/SKILL.md"
CHECK = f"{FOLDER}/scripts/check_branch.py"
RULINGS = "{root}/sources/rulings.json"

NAMES = "name: name-branch\ndescription: Name a git branch for a task."
HOOK = """hooks:
  Stop:
    - hooks:
        - type: command
          command: '"${CLAUDE_PLUGIN_ROOT}"/skills/name-branch/scripts/check_branch.py --hook'
          once: true"""
APART = "context: fork\nbackground: false"  # what a skill that runs apart has in its hook's place
FRONT = f"{NAMES}\narguments: [task]\nmodel: haiku\neffort: low\n{HOOK}"
HEADINGS = ("# Name branch", "## In", "## Out", "## Think", "## Act")
NO_ROWS = "| Input | What it must hold |\n|---|---|"
TABLE = f"{NO_ROWS}\n| `task` | A title and a few lines |"
FIRST = "1. Check the task against `## In`."  # Act's first step
STEP = "2. Name a git branch for the task."  # the line that says R1
LAST = "3. Run `${CLAUDE_SKILL_DIR}/scripts/check_branch.py <the file>` as it stands, never through `python`."


def skill_md(front: str = FRONT, headings: tuple[str, ...] = HEADINGS, **parts: str) -> dict[str, str]:
    """Build a written SKILL.md, by its path in a case's folder; `parts` gives another table, think, or Act step."""
    under = {"## In": parts.get("table", TABLE), "## Think": parts.get("think", "- Which type fits the task?")}
    body = [line for heading in headings for line in (heading, under.get(heading, "")) if line]
    steps = [parts.get("first", FIRST), parts.get("step", STEP), parts.get("last", LAST)]
    return {f"{FOLDER}/SKILL.md": "\n".join(["---", front, "---", "", *body, *steps, ""])}


LIBRARY = json.loads((SKILL / "library.json").read_text(encoding="utf-8"))["skill_check"]
RUNS = f"""#!/usr/bin/env -S uv run --script
# /// script
# dependencies = ["{LIBRARY}"]
# ///
sys.exit(skill_check.main(__file__, broken))
"""  # a check, as far as check_sort.py reads one
# a written skill with no check
UNCHECKED = skill_md() | {f"{FOLDER}/rules.json": '[{"id": "B1", "rule": "the name is one line"}]'}
WRITTEN = UNCHECKED | {CHECK: RUNS}
TEACH = {"goes_to": "teach", "line": STEP}
ASKED = "Dropped the Tuesday sentence: it isn't about the work. Pick: leave it out"
CHECKED = {"goes_to": "check", "rule": "B1"}
DROP = {"goes_to": "drop", "reason": "not about the work", "question": ASKED}
# what a passing check leaves in dropped.md for R2's ruling, and what it prints
DROPPED = f"# Dropped\n\n## not about the work\n\n- {R2}, in words.md: {ASKED}\n"
COUNTED = "Dropped: 1 of 2, in {root}/sources/dropped.md\nFAILS: 0\n"
SETTINGS = {"model": "haiku", "effort": "low"}
# A reference that says R1, the ruling that names it, and the SKILL.md whose step loads it.
RULE = "Name the branch `<type>/<slug>`."
REFERENCE = {f"{FOLDER}/references/git.md": f"# Git\n\n{RULE}\n"}
REFERRED = {"goes_to": "teach", "file": "references/git.md", "line": RULE}
LOADED = skill_md(step="2. Run `cat ${CLAUDE_SKILL_DIR}/references/git.md` and follow every rule it prints.")
# A skill that only starts a workflow: its SKILL.md, with no model, effort or hook.
STARTS = skill_md(f"{NAMES}\narguments: [task]\nmetadata: {{starts: workflows/name.py}}", last="3. Start it.")


def rulings(*by_row: object, settings: object = SETTINGS) -> dict[str, str]:
    """Build the rulings file, by its path in a case's folder, from a ruling for R1, R2 and so on, and the settings."""
    ruled = {f"R{n}": ruling for n, ruling in enumerate(by_row, 1)}
    return {"sources/rulings.json": json.dumps(ruled | {"settings": settings})}


RULED = rulings(TEACH, DROP)
# A check script of the old skill that the new one still runs: its row and ruling, its name in a line, and its copy.
DRAW = "scripts/check_draw.py"
KEPT = RULED | {
    "sources/sentences.json": json.dumps([
        {"id": "R1", "source": f"old:{DRAW}", "text": f"The file {DRAW}"},
        {"id": "R2", "source": "words.md", "text": TEXTS[1]},
    ])
}
KEPT_ROW = f'R1 "The file {DRAW}"'
OLD_DRAW = {f"sources/old/{DRAW}": "draw(1)\n"}
SHARED = "# Dropped\n\n## kept, and said once with another row\n\n"  # dropped.md with no row dropped, to its first line
NONE_DROPPED = "Dropped: 0 of 2, in {root}/sources/dropped.md\n"
OLD_RULE = "another old rule says otherwise"

# Each case: the command line's flags, the files, then what dropped.md holds and what is printed before the zero count.
TELLS = {
    "a taught row said with another is listed with the line that says both": (
        OUT,
        rulings(TEACH, TEACH | {"line": f"  {STEP}", "same_as": "R1"}) | WRITTEN,
        f"{SHARED}- {R2}, in words.md, as {R1}:   {STEP}\n",
        NONE_DROPPED,
    ),
    "a checked row said with another is listed with the wording of the rule that holds both": (
        OUT,
        rulings(CHECKED, CHECKED | {"line": "Was taught.", "same_as": "R1"}) | WRITTEN,
        f"{SHARED}- {R2}, in words.md, as {R1}: the name is one line\n",
        NONE_DROPPED,
    ),
    "a taught row and a checked one that say the same are said in two places": (
        OUT,
        rulings(TEACH, CHECKED | {"same_as": "R1"}) | WRITTEN,
        f"{SHARED}- {R2}, in words.md, as {R1}: the name is one line\n",
        NONE_DROPPED,
    ),
    "a row to be said with another is listed before it is written": (
        [],
        rulings({"goes_to": "teach"}, {"goes_to": "teach", "same_as": "R1"}),
        f"{SHARED}- {R2}, in words.md, as {R1}\n",
        NONE_DROPPED,
    ),
    "dropped rows are listed under the reason they share": (
        [],
        rows(*TEXTS, "It was long.") | rulings(TEACH, DROP, DROP),
        f'{DROPPED}- R3 "It was long.", in words.md: {ASKED}\n',
        "Dropped: 2 of 3, in {root}/sources/dropped.md\n",
    ),
    "a dropped heading needs no reason and no question": (
        [],
        rows("## Act") | rulings({"goes_to": "drop"}),
        '# Dropped\n\n## a heading\n\n- R1 "## Act", in words.md\n',
        "Dropped: 1 of 1, in {root}/sources/dropped.md\n",
    ),
    "a new file may have the name of a dropped one": (
        OUT,
        rows("The file scripts/check_branch.py", source="old:scripts/check_branch.py")
        | rulings(DROP)
        | WRITTEN
        | {"sources/old/scripts/check_branch.py": "print('OK')\n"},
        (
            '# Dropped\n\n## not about the work\n\n- R1 "The file scripts/check_branch.py",'
            f" in old:scripts/check_branch.py: {ASKED}\n"
        ),
        "Dropped: 1 of 1, in {root}/sources/dropped.md\n",
    ),
    "an old row may be dropped for what another old rule says": (
        [],
        rows(TEXTS[1], source="old:SKILL.md") | rulings(DROP | {"reason": OLD_RULE}),
        f"# Dropped\n\n## {OLD_RULE}\n\n- R1 {json.dumps(TEXTS[1])}, in old:SKILL.md: {ASKED}\n",
        "Dropped: 1 of 1, in {root}/sources/dropped.md\n",
    ),
    "a row put back may still have the reason it was dropped for": (
        [],
        rulings(TEACH, TEACH | {"reason": OLD_RULE}),
        "# Dropped\n",
        NONE_DROPPED,
    ),
    "a kept row's question prints": (
        [],
        rulings(TEACH | {"question": "Q. Pick: a"}, TEACH),
        "# Dropped\n",
        f"{NONE_DROPPED}Q1: Q. Pick: a\n",
    ),
    "the settings' question prints after the rows'": (
        [],
        rulings(TEACH, TEACH | {"question": "Q. Pick: a"}, settings=SETTINGS | {"question": "S. Pick: b"}),
        "# Dropped\n",
        f"{NONE_DROPPED}Q1: Q. Pick: a\nQ2: S. Pick: b\n",
    ),
    "each part of an old script that holds no rule is listed with why": (
        [],
        RULED
        | {
            "sources/old-rules.json": json.dumps([
                {"unit": "scripts/a.py:", "line": 1, "rule": "at most 4 words", "reads": "output"},
                {"unit": "scripts/a.py:load", "line": 3, "none": "only reads the file"},
            ])
        },
        f"{DROPPED}\n## part of an old script with no rule\n\n- scripts/a.py:load, line 3: only reads the file\n",
        "Dropped: 1 of 2, in {root}/sources/dropped.md\n",
    ),
    "a rule on the steps is dropped": (
        [],
        rows(TEXTS[1], reads="steps") | rulings(DROP),
        DROPPED.replace("R2", "R1"),
        "Dropped: 1 of 1, in {root}/sources/dropped.md\n",
    ),
}

# Each case: the command line's flags, then the files beside the rows.
PASSES = {
    "every row has a ruling": ([], RULED),
    "a dropped row may still name one it said the same as, whatever came of that one": (
        [],
        rulings(TEACH, DROP | {"same_as": "R9"}),
    ),
    "written: SKILL.md holds the teach row's line": (OUT, RULED | WRITTEN),
    "written: a heading inside fenced code doesn't count": (
        OUT,
        RULED | WRITTEN | skill_md(step=f"{STEP}\n```\n## In\n```"),
    ),
    "written: a comment in indented code is no heading": (
        OUT,
        RULED | WRITTEN | skill_md(step=f"{STEP}\n\n        # a comment"),
    ),
    "written: a SKILL.md may have no Think section": (
        OUT,
        RULED | WRITTEN | skill_md(headings=("# Name branch", "## In", "## Out", "## Act")),
    ),
    "written: a $ after a backslash is only a $": (
        OUT,
        RULED | WRITTEN | skill_md(step=f"{STEP}\nA price is \\$100."),
    ),
    "written: a skill may take no inputs": (
        OUT,
        RULED | WRITTEN | skill_md(FRONT.replace("[task]", "[]"), table=NO_ROWS),
    ),
    "written: the last step may run over several lines": (
        OUT,
        RULED
        | WRITTEN
        | skill_md(last="3. Check it:\n   `${CLAUDE_SKILL_DIR}/scripts/check_branch.py`,\n   never through `python`."),
    ),
    "written: a skill that runs apart has no hook": (OUT, RULED | WRITTEN | skill_md(FRONT.replace(HOOK, APART))),
    "written: a skill that only starts a workflow has no check, hook, model or effort": (
        OUT,
        RULED | STARTS | {"made/workflows/name.py": ""},
    ),
    "written: the reference a ruling names holds the teach row's line": (
        OUT,
        rulings(REFERRED, DROP) | WRITTEN | REFERENCE | LOADED,
    ),
    "written: rules.json holds the check row's rule": (
        OUT,
        rulings(CHECKED, DROP) | WRITTEN,
    ),
    "written: an old check script that is kept is beside the new check": (
        OUT,
        KEPT | WRITTEN | OLD_DRAW | {f"{FOLDER}/{DRAW}": "draw(1)\n"},
    ),
    "written: the line a dropped row names is no longer there": (
        OUT,
        rulings(TEACH, DROP | {"line": "2. Note the day."}) | WRITTEN,
    ),
    "written: the rule a dropped row names is no longer there": (
        OUT,
        rulings(TEACH, DROP | {"rule": "B2"}) | WRITTEN,
    ),
    "written: a kept row names the line a dropped row names": (
        OUT,
        rulings(TEACH, DROP | {"line": STEP}) | WRITTEN,
    ),
}


def shape(
    rule: str, *changed: dict[str, str], base: dict[str, str] = WRITTEN
) -> tuple[list[str], dict[str, str], str, str]:
    """Build a broken case from a written skill with some files changed, for a rule on SKILL.md as a whole."""
    files = RULED | base
    for each in changed:
        files |= each
    return OUT, files, rule, SKILL_MD


# Each case: the flags, the files beside the rows, then the rule a file breaks that can't be read, and which it is.
UNREAD = {
    "sentences.json isn't JSON": (
        [],
        RULED | {"sources/sentences.json": "["},
        "S1",
        "{root}/sources/sentences.json",
    ),
    "rulings.json isn't there": ([], {}, "S1", RULINGS),
    "SKILL.md isn't there": (OUT, RULED, "W1", SKILL_MD),
}
# Each case: the flags, the files beside the rows, then the broken rule and where it broke.
BREAKS = {
    "S2: a row has no ruling": ([], rulings(TEACH, None), "S2", R2),
    "S3: a dropped row has no question": ([], rulings(TEACH, {"goes_to": "drop", "reason": "said"}), "S3", R2),
    "S3: a dropped row has no reason": ([], rulings(TEACH, {"goes_to": "drop", "question": ASKED}), "S3", R2),
    "S3: a kept row's question has no pick": ([], rulings(TEACH | {"question": "Dropped the push."}, DROP), "S3", R1),
    "S3: a dropped comment in indented code is no heading": (
        [],
        rows("    # send it\n    git push") | rulings({"goes_to": "drop"}),
        "S3",
        'R1 "    # send it\\n    git push"',
    ),
    "S6: a rule on the steps is kept": ([], rows(TEXTS[0], reads="steps") | rulings(TEACH), "S6", R1),
    "S7: there are no settings": ([], rulings(TEACH, DROP, settings=None), "S7", RULINGS),
    "S7: the settings give no model": ([], rulings(TEACH, DROP, settings={"effort": "low"}), "S7", RULINGS),
    "S7: the settings give no effort": ([], rulings(TEACH, DROP, settings={"model": "haiku"}), "S7", RULINGS),
    "S7: the settings' question has no pick": (
        [],
        rulings(TEACH, DROP, settings=SETTINGS | {"question": "No words give the model."}),
        "S7",
        RULINGS,
    ),
    "S9: a row of the owner's words is dropped for an old rule": (
        [],
        rulings(TEACH, DROP | {"reason": OLD_RULE}),
        "S9",
        R2,
    ),
    "S9: a row of the owner's words is dropped as a step Claude took": (
        [],
        rulings(TEACH, DROP | {"reason": "about the steps Claude took"}),
        "S9",
        R2,
    ),
    "S8: a row says the same as one that is dropped": ([], rulings(TEACH | {"same_as": "R2"}, DROP), "S8", R1),
    "S8: a row says the same as one that isn't there": ([], rulings(TEACH | {"same_as": "R9"}, DROP), "S8", R1),
    "S8: a row says the same as itself": ([], rulings(TEACH | {"same_as": "R1"}, DROP), "S8", R1),
    "S8: a row says the same as one that points to a third": (
        [],
        rows(*TEXTS, "Pick a name.") | rulings(TEACH | {"same_as": "R2"}, TEACH | {"same_as": "R3"}, TEACH),
        "S8",
        R1,
    ),
    "W19: two rows that say the same are said on two lines": (
        OUT,
        rulings(TEACH, TEACH | {"line": FIRST, "same_as": "R1"}) | WRITTEN,
        "W19",
        R2,
    ),
    "W19: two rows that say the same are held by two rules": (
        OUT,
        rulings(CHECKED, {"goes_to": "check", "rule": "B2", "same_as": "R1"})
        | WRITTEN
        | {f"{FOLDER}/rules.json": '[{"id": "B1"}, {"id": "B2"}]'},
        "W19",
        R2,
    ),
    "W2: SKILL.md doesn't hold the teach row's line": (
        OUT,
        rulings(TEACH | {"line": "2. Name the branch."}, DROP) | WRITTEN,
        "W2",
        R1,
    ),
    "W2: the reference a ruling names doesn't hold the teach row's line": (
        OUT,
        rulings(REFERRED | {"line": "Name the branch."}, DROP) | WRITTEN | REFERENCE | LOADED,
        "W2",
        R1,
    ),
    "W3: rules.json doesn't hold the check row's rule": (
        OUT,
        rulings({"goes_to": "check", "rule": "B2"}, DROP) | WRITTEN,
        "W3",
        R1,
    ),
    "W4: SKILL.md doesn't name the reference a ruling names": (
        OUT,
        rulings(REFERRED, DROP) | WRITTEN | REFERENCE,
        "W4",
        "references/git.md",
    ),
    "W5: SKILL.md's name isn't its folder's name": shape(
        "W5", skill_md(FRONT.replace("name: name-branch", "name: branch-name"))
    ),
    "W6: there is no title": shape("W6", skill_md(headings=HEADINGS[1:])),
    "W6: a section stands where the title goes": shape("W6", skill_md(headings=("## Purpose", *HEADINGS[1:]))),
    "W6: a section comes twice": shape("W6", skill_md(headings=(*HEADINGS[:3], *HEADINGS[2:]))),
    "W6: a section is missing": shape("W6", skill_md(headings=("# Name branch", "## In", "## Think", "## Act"))),
    "W6: the sections are out of order": shape(
        "W6", skill_md(headings=("# Name branch", "## In", "## Think", "## Out", "## Act"))
    ),
    "W6: there is a fifth section": shape("W6", skill_md(headings=(*HEADINGS[:-1], "## Notes", "## Act"))),
    "W7: the description is in the body, not the frontmatter": shape(
        "W7",
        skill_md(
            FRONT.replace("\ndescription: Name a git branch for a task.", ""),
            step=f"{STEP}\ndescription: Name a git branch.",
        ),
    ),
    "W7: the frontmatter isn't YAML": shape("W7", skill_md(FRONT.replace("Name a git", "Name it: a git"))),
    "W7: there is no frontmatter": shape("W7", {f"{FOLDER}/SKILL.md": f"# Name branch\n{STEP}\n"}),
    "W8: Think holds no question": shape("W8", skill_md(think="")),
    "W8: a later line of Think isn't a question": shape(
        "W8", skill_md(think="- Which type fits the task?\n- Pick the type that fits.")
    ),
    "W9: Act's first step doesn't name In": shape("W9", skill_md(first="1. Read the task.")),
    "W10: there is no model": shape("W10", skill_md(FRONT.replace("model: haiku\n", ""))),
    "W10: the effort isn't the settings'": shape("W10", skill_md(FRONT.replace("effort: low", "effort: high"))),
    "W10: the arguments aren't a list": shape("W10", skill_md(FRONT.replace("[task]", "task"), table=NO_ROWS)),
    "W11: there is no hook": shape("W11", skill_md(FRONT.replace(HOOK, ""))),
    "W11: a skill that runs apart has a hook": shape("W11", skill_md(f"{FRONT}\n{APART}")),
    "W11: a skill that runs apart doesn't say its caller waits": shape(
        "W11", skill_md(FRONT.replace(HOOK, "context: fork"))
    ),
    "W11: a skill with a hook says its caller waits": shape("W11", skill_md(f"{FRONT}\nbackground: false")),
    "W11: the hook finds its script by the skill's folder": shape(
        "W11", skill_md(FRONT.replace('"${CLAUDE_PLUGIN_ROOT}"/skills/name-branch', "${CLAUDE_SKILL_DIR}"))
    ),
    "W11: the hook runs more than once": shape("W11", skill_md(FRONT.replace("\n          once: true", ""))),
    "W11: there is a second hook": shape("W11", skill_md(f"{FRONT}\n  PreToolUse: []")),
    "W11: the check can't be run": shape("W11", {CHECK: RUNS.partition("\n")[2]}),
    "W12: there is no check": shape("W12", base=UNCHECKED),
    "W12: there are two checks": shape("W12", {f"{FOLDER}/scripts/check_slug.py": "#!/bin/sh\n"}),
    "W12: the workflow it starts isn't there": shape(
        "W12", skill_md(f"{FRONT}\nmetadata: {{starts: workflows/name.py}}"), base=UNCHECKED
    ),
    "W13: In is a list": shape("W13", skill_md(table="- `task`: a title and a few lines.")),
    "W13: the table has other heads": shape("W13", skill_md(table=TABLE.replace("What it must hold", "What"))),
    "W13: the rows are in another order": shape(
        "W13", skill_md(FRONT.replace("[task]", "[out, task]"), table=f"{TABLE}\n| `out` | A folder |")
    ),
    "W13: an input has no row": shape("W13", skill_md(FRONT.replace("[task]", "[task, out]"))),
    "W13: a row isn't an input": shape("W13", skill_md(table=f"{TABLE}\n| `repo` | The repository |")),
    "W14: the last step doesn't run the check": shape("W14", skill_md(last=f"{LAST}\n4. Reply with the name.")),
    "W14: the last step doesn't say how to start the check": shape(
        "W14", skill_md(last="3. Run `${CLAUDE_SKILL_DIR}/scripts/check_branch.py` on the reply.")
    ),
    "W16: the check ends in another way": shape("W16", {CHECK: RUNS.replace("sys.exit(", "print(")}),
    "W15: an input's name follows a $": shape("W15", skill_md(step=f"{STEP}\nIts title is in $task.")),
    "W15: all the arguments are filled in": shape("W15", skill_md(step=f"{STEP}\nThe task: $ARGUMENTS")),
    "W15: the first argument is filled in": shape("W15", skill_md(step=f"{STEP}\nThe task: $0")),
    "W17: a script the skill still runs isn't there": (OUT, KEPT | WRITTEN | OLD_DRAW, "W17", KEPT_ROW),
    "W17: a script the skill still runs was changed": (
        OUT,
        KEPT | WRITTEN | OLD_DRAW | {f"{FOLDER}/scripts/check_draw.py": "draw(2)\n"},
        "W17",
        KEPT_ROW,
    ),
    "W17: an old file that was dropped is still there": (
        OUT,
        rows("The file .gitignore", source="old:.gitignore")
        | rulings(DROP)
        | WRITTEN
        | {"sources/old/.gitignore": "*.log\n", f"{FOLDER}/.gitignore": "*.log\n"},
        "W17",
        'R1 "The file .gitignore"',
    ),
    "W18: the skill still says a dropped row": (OUT, rulings(TEACH, DROP | {"line": FIRST}) | WRITTEN, "W18", R2),
    "W18: a reference still says a dropped row": (
        OUT,
        rulings(TEACH, DROP | {"file": "references/git.md", "line": RULE}) | WRITTEN | REFERENCE,
        "W18",
        R2,
    ),
    "W18: a rule still holds a dropped row": (OUT, rulings(TEACH, DROP | {"rule": "B1"}) | WRITTEN, "W18", R2),
    "W16: the check names another version of skill_check": shape("W16", {CHECK: RUNS.replace("@", "@ old ")}),
    "W16: the check doesn't call skill_check": shape("W16", {CHECK: RUNS.replace("skill_check.main", "main")}),
    "W16: an old check was kept": shape("W16", {CHECK: "#!/usr/bin/env python3\nprint('OK')\n"}),
}


def run(root: Path, flags: list[str], files: dict[str, str]) -> tuple[int, str, list[str]]:
    """Write a case's files, one that starts `#!` runnable, and run main() on them.

    Gives the exit code, what it printed, and what dropped.md holds, when it is there.
    """
    for name, text in (ROWS | files).items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
        (root / name).chmod(0o755 if text.startswith("#!") else 0o644)
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        code = check_sort.main([str(root / "sources"), *(flag.format(root=root) for flag in flags)])
    return code, printed.getvalue(), [path.read_text(encoding="utf-8") for path in root.glob("sources/dropped.md")]


class TestMain(unittest.TestCase):
    """main() prints a line per broken rule, or the dropped rows' count and the questions, then the count."""

    def test_main_succeeds(self) -> None:
        """Rulings and a written skill that break no rule print the zero count."""
        for name, (flags, files) in PASSES.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)

                # Act
                result = run(root, flags, files)

                # Assert
                self.assertEqual(result, (0, COUNTED.format(root=root), [DROPPED]))

    def test_main_succeeds_with_something_to_tell(self) -> None:
        """The dropped rows go in dropped.md and their count prints; every other question prints."""
        for name, (flags, files, listed, lines) in TELLS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)

                # Act
                result = run(root, flags, files)

                # Assert
                self.assertEqual(result, (0, f"{lines.format(root=root)}FAILS: 0\n", [listed]))

    def test_main_fails(self) -> None:
        """A broken rule prints its id, where it broke, what it says and its fix, then the count; nothing is told."""
        for name, (flags, files, rule, place) in BREAKS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                line = f"{rule} {place.format(root=root)}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}\n"

                # Act
                result = run(root, flags, files)

                # Assert
                self.assertEqual(result, (1, f"{line}FAILS: 1\n", []))

    def test_main_fails_with_a_file_it_cant_read(self) -> None:
        """A file that can't be read prints its line and no count, since what else is broken isn't known."""
        for name, (flags, files, rule, place) in UNREAD.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                line = f"{rule} {place.format(root=root)}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}\n"

                # Act
                result = run(root, flags, files)

                # Assert
                self.assertEqual(result, (1, line, []))


if __name__ == "__main__":
    unittest.main()
