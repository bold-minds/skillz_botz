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

from tools import call_skill

# A stand-in claude. It stops unless background commands are off, logs the prompt, marks a resumed call as a fix, and
# replies with the settings it was given.
CLAUDE = f"""#!{sys.executable}
import json, os, pathlib, sys
if os.environ.get("CLAUDE_CODE_DISABLE_BACKGROUND_TASKS") != "1":
    sys.exit("background commands are on")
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
    "modelUsage": {{value("--model"): {{}}}},
}}))
"""
BROKEN = f"#!{sys.executable}\nimport sys\nsys.stderr.write('boom\\n')\nsys.exit(1)\n"

WORK = {"skill/work.md": "Rule the rows in {doc}.\n"}
CLAUDE_STEP = {"type": "claude", "cmd": "work.md"}
DONE = f"done, session s1; model {call_skill.DEFAULTS['model']}, $0.250"
QUESTION = "Q1: Keep the cap? Pick: keep"
FIXED = {"type": "script", "cmd": "test -f bin/fixed", "fix": "work.md"}  # passes once the stand-in was resumed
COUNTED = {"type": "script", "cmd": "./count.sh", "fix": "work.md"}  # a check that prints a count, as count() writes it
# a check that finds a file it can't read after the first fix and the third, and all is well after the fourth
UNCOUNTED = """#!/bin/sh
case $(grep -o ==== bin/prompts | wc -l) in
  0) echo FAILS: 5; exit 1 ;;
  2) echo FAILS: 3; exit 1 ;;
  [13]) echo not JSON; exit 1 ;;
esac
"""
PROMPT = "Rule the rows in ROOT/doc.md.\n\nInputs:\n- skill: ROOT/skill\n- doc: ROOT/doc.md\n"
TOLD = call_skill.DEFAULTS["fix_prompt"].format  # the fix Claude is told, from a failed cmd and its lines


def skill(*steps: dict[str, object], inputs: tuple[str, ...] = (), **optional: str) -> dict[str, str]:
    """Build a skill.json, by its path in a case's folder, from its steps, its inputs' names, and the optional ones."""
    named = [{"name": name, "must": f"the {name}"} for name in inputs]
    named += [{"name": name, "must": f"the {name}", "default": default} for name, default in optional.items()]
    return {"skill/skill.json": json.dumps({"inputs": named, "steps": steps})}


def script(cmd: str) -> dict[str, object]:
    """Build a script step."""
    return {"type": "script", "cmd": cmd}


def count(left: str, lines: int = 0) -> str:
    """Build a check that prints some lines, then what is left broken, given how many prompts `told` claude so far."""
    told = "told=$(grep -o ==== bin/prompts | wc -l)"
    return f'#!/bin/sh\nseq {lines}\n{told}\nleft=$(({left}))\necho "FAILS: $left"\ntest "$left" -eq 0\n'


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
    "a Claude step gets its work file and the inputs, on run.json's model": (
        skill(CLAUDE_STEP, inputs=("doc",)) | WORK | {"bin/claude": CLAUDE},
        ["doc=ROOT/doc.md"],
        [f"step 1 claude: work.md: {DONE}"],
        [PROMPT],
    ),
    "a failing script hands its lines to Claude in the work file's session, then runs again": (
        skill(CLAUDE_STEP, FIXED, inputs=("doc",)) | WORK | {"bin/claude": CLAUDE},
        ["doc=ROOT/doc.md"],
        [
            f"step 1 claude: work.md: {DONE}",
            "step 2 script: test -f bin/fixed: fail",
            f"  fix: claude work.md: {DONE}",
            "step 2 script: test -f bin/fixed: success",
        ],
        [PROMPT, TOLD(cmd="test -f bin/fixed", lines="(no output)")],
    ),
    "a script goes back for as long as its count falls": (
        skill(COUNTED, inputs=("doc",)) | WORK | {"bin/claude": CLAUDE, "count.sh": count("2 - told")},
        ["doc=ROOT/doc.md"],
        [
            "step 1 script: ./count.sh: fail",
            "  FAILS: 2",
            f"  fix: claude work.md: {DONE}",
            "step 1 script: ./count.sh: fail",
            "  FAILS: 1",
            f"  fix: claude work.md: {DONE}",
            "step 1 script: ./count.sh: success",
            "  FAILS: 0",
        ],
        [f"{PROMPT}\n{TOLD(cmd='./count.sh', lines='FAILS: 2')}", TOLD(cmd="./count.sh", lines="FAILS: 1")],
    ),
    "a round with no count uses up a retry, and a new low after it gives it back": (
        skill(COUNTED | {"retry": 2}, inputs=("doc",)) | WORK | {"bin/claude": CLAUDE, "count.sh": UNCOUNTED},
        ["doc=ROOT/doc.md"],
        [
            "step 1 script: ./count.sh: fail",
            "  FAILS: 5",
            f"  fix: claude work.md: {DONE}",
            "step 1 script: ./count.sh: fail",
            "  not JSON",
            f"  fix: claude work.md: {DONE}",
            "step 1 script: ./count.sh: fail",
            "  FAILS: 3",
            f"  fix: claude work.md: {DONE}",
            "step 1 script: ./count.sh: fail",
            "  not JSON",
            f"  fix: claude work.md: {DONE}",
            "step 1 script: ./count.sh: success",
        ],
        [
            f"{PROMPT}\n{TOLD(cmd='./count.sh', lines='FAILS: 5')}",
            TOLD(cmd="./count.sh", lines="not JSON"),
            TOLD(cmd="./count.sh", lines="FAILS: 3"),
            TOLD(cmd="./count.sh", lines="not JSON"),
        ],
    ),
    "a fix gets the first hundred lines and the count": (
        skill(COUNTED, inputs=("doc",)) | WORK | {"bin/claude": CLAUDE, "count.sh": count("told ? 0 : 101", lines=101)},
        ["doc=ROOT/doc.md"],
        [
            "step 1 script: ./count.sh: fail",
            *(f"  {number}" for number in range(1, 102)),
            "  FAILS: 101",
            f"  fix: claude work.md: {DONE}",
            "step 1 script: ./count.sh: success",
            *(f"  {number}" for number in range(1, 102)),
            "  FAILS: 0",
        ],
        [f"{PROMPT}\n{TOLD(cmd='./count.sh', lines='\n'.join([*map(str, range(1, 101)), 'FAILS: 101']))}"],
    ),
    "an optional input that isn't given takes its default, made from the others' full paths": (
        skill(script("echo {log}"), inputs=("doc",), log="{doc.parent.parent}/logs/{doc.stem}.log"),
        ["doc=ROOT/docs/doc.md"],
        ["step 1 script: echo ROOT/logs/doc.log: success", "  ROOT/logs/doc.log"],
        [],
    ),
    "an optional input that is given keeps its value": (
        skill(script("echo {log}"), log="other.log"),
        ["log=ROOT/doc.log"],
        ["step 1 script: echo ROOT/doc.log: success", "  ROOT/doc.log"],
        [],
    ),
    "a script's question prints at the end, whatever runs after it": (
        skill(script(f"echo '{QUESTION}'"), script("true")),
        [],
        [f"step 1 script: echo '{QUESTION}': success", "step 2 script: true: success", QUESTION],
        [],
    ),
    "each script's questions print at the end": (
        skill(script(f"echo '{QUESTION}'"), script("printf 'Q1: Red? Pick: no'")),
        [],
        [
            f"step 1 script: echo '{QUESTION}': success",
            "step 2 script: printf 'Q1: Red? Pick: no': success",
            QUESTION,
            "Q1: Red? Pick: no",
        ],
        [],
    ),
    "a script that runs again asks only what it asked last": (
        skill(script("echo 'Q1: Red? Pick: no'"), script(f"echo '{QUESTION}'")),
        [],
        [
            "step 1 script: echo 'Q1: Red? Pick: no': success",
            f"step 2 script: echo '{QUESTION}': success",
            QUESTION,
        ],
        [],
    ),
    "a script that runs again and asks nothing has no question left": (
        skill(script(f"echo '{QUESTION}'"), script("echo settled")),
        [],
        [f"step 1 script: echo '{QUESTION}': success", "step 2 script: echo settled: success", "  settled"],
        [],
    ),
}

# Each case: the files, the pairs given, the lines printed before the last one, and the step the last one names.
STOPS = {
    "a script that asked, then fails: what it asked is still open": (
        {"ask.sh": f'#!/bin/sh\ntest -z "$1" && echo "{QUESTION}"\n'} | skill(script("./ask.sh"), script("./ask.sh x")),
        [],
        ["step 1 script: ./ask.sh: success", "step 2 script: ./ask.sh x: fail", QUESTION],
        2,
    ),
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
    "a cmd names a place that is no input": (
        skill(script("test -f {doc}")),
        [],
        ["call-skill: skill.json names {doc}, which isn't an input"],
        0,
    ),
    "a work file isn't in the skill": (
        skill(CLAUDE_STEP),
        [],
        ["call-skill: work file work.md isn't in ROOT/skill"],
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
        ["step 1 script: false: fail", f"  fix: claude work.md: {DONE}", "step 1 script: false: fail"],
        1,
    ),
    "the count falls once, then stays: only the round it stayed in uses up the one retry": (
        skill(COUNTED) | WORK | {"bin/claude": CLAUDE, "bin/prompts": "", "count.sh": count("told ? 1 : 2")},
        [],
        [
            "step 1 script: ./count.sh: fail",
            "  FAILS: 2",
            f"  fix: claude work.md: {DONE}",
            "step 1 script: ./count.sh: fail",
            "  FAILS: 1",
            f"  fix: claude work.md: {DONE}",
            "step 1 script: ./count.sh: fail",
            "  FAILS: 1",
        ],
        1,
    ),
    "the count goes up and down with no new low: the retries run out": (
        skill(COUNTED | {"retry": 2})
        | WORK
        | {"bin/claude": CLAUDE, "bin/prompts": "", "count.sh": count("1 + told % 2")},
        [],
        [
            "step 1 script: ./count.sh: fail",
            "  FAILS: 1",
            f"  fix: claude work.md: {DONE}",
            "step 1 script: ./count.sh: fail",
            "  FAILS: 2",
            f"  fix: claude work.md: {DONE}",
            "step 1 script: ./count.sh: fail",
            "  FAILS: 1",
        ],
        1,
    ),
    "a fix that fails stops the run": (
        skill(script("false") | {"fix": "work.md"}) | WORK | {"bin/claude": BROKEN},
        [],
        ["step 1 script: false: fail", "  fix: claude work.md: claude failed: boom"],
        1,
    ),
    "claude isn't on PATH": (skill(CLAUDE_STEP) | WORK, [], ["step 1 claude: work.md: claude isn't on PATH"], 1),
    "claude fails": (
        skill(CLAUDE_STEP) | WORK | {"bin/claude": BROKEN},
        [],
        ["step 1 claude: work.md: claude failed: boom"],
        1,
    ),
}


def write(root: Path, files: dict[str, str]) -> None:
    """Write a case's files under its folder, each one runnable, with the folder's path for ROOT."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text.replace("ROOT", str(root)), encoding="utf-8")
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
