# Copyright 2026 Bold Minds
"""Unit tests for tools/call_skill.py: each case's skill in a fresh folder, a stand-in claude, then all a run prints."""

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import call_skill

# A stand-in claude. It logs the prompt, marks a resumed call as a fix, and replies with the settings it was given.
CLAUDE = f"""#!{sys.executable}
import json, pathlib, sys
args, here = sys.argv[1:], pathlib.Path(__file__).parent
value = lambda flag: args[args.index(flag) + 1] if flag in args else ""
with (here / "prompts").open("a") as log:
    log.write(sys.stdin.read() + "====")
if value("--resume"):
    (here / "fixed").touch()
print(json.dumps({{
    "session_id": value("--resume") or "s1",
    "result": "Done.",
    "total_cost_usd": 0.25,
    "modelUsage": {{value("--model") + value("--effort"): {{}}}},
}}))
"""
BROKEN = f"#!{sys.executable}\nimport sys\nsys.stderr.write('boom\\n')\nsys.exit(1)\n"

WORK = {"skill/work.md": "Rule the rows in {doc}.\n"}
OURS = {"type": "claude", "cmd": "work.md", "model": "opus", "effort": "high"}
PLAIN = {"type": "claude", "cmd": "work.md"}
DONE = "done, session s1; model opushigh, $0.250"
DEFAULT = f"done, session s1; model {call_skill.DEFAULTS['model']}, $0.250"
QUESTION = "Q1: Keep the cap? Pick: keep"
FIXED = {"type": "script", "cmd": "test -f bin/fixed", "fix": "work.md"}  # passes once the stand-in was resumed
PROMPT = "Rule the rows in ROOT/doc.md.\n\nInputs:\n- skill: ROOT/skill\n- doc: ROOT/doc.md\n"
BARE = "Rule the rows in {doc}.\n\nInputs:\n- skill: ROOT/skill\n"  # the prompt when the skill has no inputs
TOLD = call_skill.DEFAULTS["fix_prompt"].format  # the fix Claude is told, from a failed cmd and its lines


def skill(*steps: dict[str, object], inputs: tuple[str, ...] = ()) -> dict[str, str]:
    """Build a skill.json from its steps and its inputs' names.

    Returns:
        The file, by its path in a case's folder.

    """
    named = [{"name": name, "must": f"the {name}"} for name in inputs]
    return {"skill/skill.json": json.dumps({"inputs": named, "steps": steps})}


def script(cmd: str) -> dict[str, object]:
    """Build a script step.

    Returns:
        The step.

    """
    return {"type": "script", "cmd": cmd}


# Each case: the files, the pairs given, the lines printed and the prompts claude got. ROOT is the case's folder.
RUNS = {
    "script steps run in order, each with its lines under it": (
        skill(script("echo listed"), script("test -d skill")),
        [],
        ["step 1 script: echo listed: success", "  listed", "step 2 script: test -d skill: success"],
        [],
    ),
    "an input fills its place in a cmd, and so does the skill's folder": (
        skill(script("test -f {doc} -a -d {skill}"), inputs=("doc",)) | {"doc.md": ""},
        ["doc=ROOT/doc.md"],
        ["step 1 script: test -f ROOT/doc.md -a -d ROOT/skill: success"],
        [],
    ),
    "a Claude step gets its work file and the inputs, on the step's model and effort": (
        skill(OURS, inputs=("doc",)) | WORK | {"bin/claude": CLAUDE},
        ["doc=ROOT/doc.md"],
        [f"step 1 claude: work.md: {DONE}"],
        [PROMPT],
    ),
    "a Claude step with no settings runs on the default model": (
        skill(PLAIN) | WORK | {"bin/claude": CLAUDE},
        [],
        [f"step 1 claude: work.md: {DEFAULT}"],
        [BARE],
    ),
    "a failing script hands its lines to Claude in the work file's session, then runs again": (
        skill(OURS, FIXED, inputs=("doc",)) | WORK | {"bin/claude": CLAUDE},
        ["doc=ROOT/doc.md"],
        [
            f"step 1 claude: work.md: {DONE}",
            "step 2 script: test -f bin/fixed: fail",
            f"  fix: claude work.md: {DONE}",
            "step 2 script: test -f bin/fixed: success",
        ],
        [PROMPT, TOLD(cmd="test -f bin/fixed", lines="(no output)")],
    ),
    "a script's question prints once, at the end": (
        skill(script(f"echo '{QUESTION}'"), script(f"echo '{QUESTION}'"), script("true")),
        [],
        [
            f"step 1 script: echo '{QUESTION}': success",
            f"step 2 script: echo '{QUESTION}': success",
            "step 3 script: true: success",
            QUESTION,
        ],
        [],
    ),
}

# Each case: the files, the pairs given, the lines printed before the last one, and the step the last one names.
STOPS = {
    "skill.json isn't there": (
        {},
        [],
        ["call-skill: ROOT/skill/skill.json: can't be read: No such file or directory"],
        0,
    ),
    "skill.json isn't JSON": (
        {"skill/skill.json": "{"},
        [],
        ["call-skill: ROOT/skill/skill.json: isn't JSON: Expecting property name enclosed in double quotes, line 1"],
        0,
    ),
    "skill.json doesn't match the schema": (
        {"skill/skill.json": '{"inputs": []}'},
        [],
        ["call-skill: ROOT/skill/skill.json: top level: 'steps' is a required property"],
        0,
    ),
    "an input isn't given": (skill(script("true"), inputs=("doc",)), [], ["Missing: doc: the doc"], 0),
    "a pair isn't <input>=<path>": (skill(script("true")), ["doc"], ["call-skill: 'doc' isn't <input>=<path>"], 0),
    "a pair names no input": (
        skill(script("true")),
        ["doc=doc.md"],
        ["call-skill: 'doc' isn't an input of skill: none"],
        0,
    ),
    "an input is given twice": (
        skill(script("true"), inputs=("doc",)),
        ["doc=first.md", "doc=second.md"],
        ["call-skill: input 'doc' is given twice"],
        0,
    ),
    "skill.json names an input twice": (
        skill(script("true"), inputs=("doc", "doc")),
        ["doc=doc.md"],
        ["call-skill: skill.json names input 'doc' twice"],
        0,
    ),
    "a cmd names a place that is no input": (
        skill(script("test -f {doc}")),
        [],
        ["call-skill: skill.json names {doc}, which isn't an input"],
        0,
    ),
    "a work file isn't in the skill": (skill(PLAIN), [], ["call-skill: work file work.md isn't in ROOT/skill"], 0),
    "a cmd doesn't split into words": (
        skill(script("echo 'open")),
        [],
        ["call-skill: cmd \"echo 'open\" doesn't split into words: No closing quotation"],
        0,
    ),
    "a script fails with no fix: its lines print and the run stops": (
        skill(script("sh -c 'echo broken; exit 1'")),
        [],
        ["step 1 script: sh -c 'echo broken; exit 1': fail", "  broken"],
        1,
    ),
    "a script can't start": (
        skill(script("nowhere/run.sh")),
        [],
        [
            "step 1 script: nowhere/run.sh: fail",
            "  couldn't start: [Errno 2] No such file or directory: 'nowhere/run.sh'",
        ],
        1,
    ),
    "the fixes run out: Claude fixes once, the script fails again and the run stops": (
        skill(script("false") | {"fix": "work.md"}) | WORK | {"bin/claude": CLAUDE},
        [],
        ["step 1 script: false: fail", f"  fix: claude work.md: {DEFAULT}", "step 1 script: false: fail"],
        1,
    ),
    "a fix that fails stops the run": (
        skill(script("false") | {"fix": "work.md"}) | WORK | {"bin/claude": BROKEN},
        [],
        ["step 1 script: false: fail", "  fix: claude work.md: claude failed: boom"],
        1,
    ),
    "claude isn't on PATH": (skill(PLAIN) | WORK, [], ["step 1 claude: work.md: claude isn't on PATH"], 1),
    "claude fails": (
        skill(PLAIN) | WORK | {"bin/claude": BROKEN},
        [],
        ["step 1 claude: work.md: claude failed: boom"],
        1,
    ),
    "a work file isn't text": (
        skill(PLAIN) | {"skill/work.md": "\udcff", "bin/claude": CLAUDE},
        [],
        ["step 1 claude: work.md: the work file can't be read"],
        1,
    ),
}


def write(root: Path, files: dict[str, str]) -> None:
    """Write a case's files under its folder, each one runnable, with the folder's path for ROOT.

    A lone surrogate in a text becomes a byte that isn't UTF-8.
    """
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text.replace("ROOT", str(root)), encoding="utf-8", errors="surrogateescape")
        (root / name).chmod(0o755)


class TestCall(unittest.TestCase):
    """call() runs a skill's steps and prints each line as it happens."""

    def test_call_succeeds(self) -> None:
        """Every step runs; the lines end with the questions and the success line."""
        for name, (files, given, lines, prompts) in RUNS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, {"bin/prompts": ""} | files)
                pairs = [pair.replace("ROOT", folder) for pair in given]
                claude = shutil.which("claude", path=root / "bin")
                expected = [line.replace("ROOT", folder) for line in [*lines, "call-skill: success"]]
                asked = "".join(f"{prompt}====" for prompt in prompts).replace("ROOT", folder)
                printed: list[str] = []

                # Act
                code = call_skill.call(root / "skill", pairs, claude, root, printed.append)

                # Assert
                self.assertEqual(
                    (printed, code, (root / "bin" / "prompts").read_text(encoding="utf-8")),
                    (expected, 0, asked),
                )

    def test_call_fails(self) -> None:
        """A run that can't start, or a step that fails, prints why and the step it stopped at."""
        for name, (files, given, lines, step) in STOPS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                write(root, files)
                claude = shutil.which("claude", path=root / "bin")
                expected = [line.replace("ROOT", folder) for line in [*lines, f"call-skill: fail at step {step}"]]
                printed: list[str] = []

                # Act
                code = call_skill.call(root / "skill", given, claude, root, printed.append)

                # Assert
                self.assertEqual((printed, code), (expected, 1))

    def test_call_fails_with_a_short_time_limit(self) -> None:
        """A script that runs past the time limit fails, and the run stops."""
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(call_skill.DEFAULTS, {"script_timeout_s": 0.2}):
            # Arrange
            root = Path(folder)
            write(root, skill(script("sleep 5")))
            printed: list[str] = []

            # Act
            code = call_skill.call(root / "skill", [], None, root, printed.append)

            # Assert
            self.assertEqual(
                (printed, code),
                (["step 1 script: sleep 5: fail", "  didn't finish in 0.2 seconds", "call-skill: fail at step 1"], 1),
            )


class TestMain(unittest.TestCase):
    """main() runs the skill named on the command line and prints the run's lines."""

    def test_main_succeeds(self) -> None:
        """The lines print, and the exit code is the run's."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            root = Path(folder)
            write(root, skill(script("true")))
            printed = io.StringIO()

            # Act
            with contextlib.redirect_stdout(printed):
                code = call_skill.main([str(root / "skill")])

            # Assert
            self.assertEqual((code, printed.getvalue()), (0, "step 1 script: true: success\ncall-skill: success\n"))


if __name__ == "__main__":
    unittest.main()
