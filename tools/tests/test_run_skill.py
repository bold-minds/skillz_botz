# Copyright 2026 Bold Minds
"""Unit tests for tools/run_skill.py: each case's plugin in a fresh folder, a stand-in claude, then all a run leaves."""

import contextlib
import fcntl
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from unittest import mock

from tools import run_skill
from tools.run_skill import Result

# A stand-in claude. It logs its session, model, effort, plugin and prompt, then gives the next reply in `replies`:
# a text, or an [error, exit code] pair.
CLAUDE = f"""#!{sys.executable}
import json, pathlib, sys
args, here = sys.argv[1:], pathlib.Path(__file__).parent
value = lambda flag: args[args.index(flag) + 1] if flag in args else ""
with (here / "calls").open("a") as log:
    flags = [value(flag) for flag in ("--resume", "--model", "--effort", "--plugin-dir")]
    log.write(json.dumps([*flags, sys.stdin.read()]) + "\\n")
reply, *rest = json.loads((here / "replies").read_text())
(here / "replies").write_text(json.dumps(rest))
if isinstance(reply, list):
    sys.stderr.write(reply[0])
    sys.exit(reply[1])
print(json.dumps({{
    "session_id": value("--resume") or "new",
    "result": reply,
    "total_cost_usd": 0.25,
    "modelUsage": {{"haiku-5": {{}}}},
}}))
"""
# A check: the reply's first line is `good`. It prints what it was given, and what is wrong.
CHECK = f"""#!{sys.executable}
import pathlib, sys
reply = pathlib.Path(sys.argv[1]).read_text().splitlines()[0]
print(f"{{reply}} isn't good, with {{' '.join(sys.argv[2:])}}")
sys.exit(reply != "good")
"""
SKILL = "---\narguments: [doc, notes]\nmodel: haiku\neffort: low\n---\n\n# Name it\n"
PLUGIN = {
    "plugin/.claude-plugin/plugin.json": '{"name": "made"}',
    "plugin/skills/name-it/SKILL.md": SKILL,
    "plugin/skills/name-it/scripts/check_name.py": CHECK,
    "doc.md": "the doc",
}
GIVEN = ["notes=", "doc=doc.md"]
INPUTS = {"doc": "doc.md", "notes": ""}
STARTED = "/made:name-it\n- doc: doc.md\n- notes: "
NEW, KEPT = "session new: haiku-5, $0.250", "session old: haiku-5, $0.250"
BAD = "bad isn't good, with doc=doc.md notes="
FIX = f"{BAD}\nFix these, then reply again as `## Out` says."
ASKED = "Q1: Keep the cap? Pick: keep"
TOLD = [ASKED, "Answer: drop it"]
HOW = 'Put the answer to Q1 in ROOT/out/r.md.answers.json, as {"Q1": "<answer>"}, then run this again'
ANSWERED = {"out/r.md.answers.json": '{"Q1": "drop it"}'}
GONE = ["No conversation found with session ID: old", 1]


def state(result: str, *, doc: str = "the doc", session: str = "new", **more: object) -> dict[str, Any]:
    """Build the state a run keeps."""
    files = {"doc": hashlib.sha256(doc.encode()).hexdigest()}
    kept = {"command": "/made:name-it", "inputs": INPUTS, "files": files, "result": result}
    return {"asked": [], "session": session} | more | kept


def stands(kept: dict[str, Any]) -> dict[str, str]:
    """Put a state in a case's files, as an earlier run left it."""
    return {"out/r.md.state.json": json.dumps(kept)}


WAITS = stands(state("waiting", session="old", questions=[ASKED]))


@dataclass
class Case:
    """A run: what is there, what claude replies, then all the run prints and leaves. ROOT is the case's folder."""

    printed: list[str]
    replies: list[Any] = field(default_factory=list)
    calls: list[tuple[str, str]] = field(default_factory=list)  # each call's session and prompt
    state: dict[str, Any] | None = None
    reply: str | None = None
    files: dict[str, str] = field(default_factory=dict)
    given: list[str] = field(default_factory=lambda: GIVEN)
    result: Result = Result.SUCCESS
    plugin: str = "plugin"
    skill: str = "name-it"
    path: str = "bin"  # where claude is looked for

    def lines(self, root: Path) -> list[str]:
        """Give the printed lines, with the case's folder for ROOT."""
        return [line.replace("ROOT", str(root)) for line in self.printed]

    def leaves(self, root: Path) -> tuple[list[Any], dict[str, Any] | None, str | None]:
        """Give what the run leaves, as left() reads it."""
        calls = [[session, "haiku", "low", str(root / self.plugin), prompt] for session, prompt in self.calls]
        return calls, self.state, self.reply


SUCCEEDS = {
    "a reply that passes its check": Case([NEW], ["good"], [("", STARTED)], state("success"), "good\n"),
    "a question the skill went on from prints": Case(
        [NEW, ASKED], [f"good\n{ASKED}"], [("", STARTED)], state("success"), f"good\n{ASKED}\n"
    ),
    "a failed check goes back to the same session": Case(
        [NEW, BAD, NEW], ["bad", "good"], [("", STARTED), ("new", FIX)], state("success"), "good\n"
    ),
    "a skill with no check, in a plugin with no manifest, its inputs on one line": Case(
        [NEW],
        ["anything"],
        [("", STARTED.replace("made", "plain"))],
        state("success") | {"command": "/plain:name-it"},
        "anything\n",
        {"plain/skills/name-it/SKILL.md": SKILL.replace("[doc, notes]", "doc notes")},
        plugin="plain",
    ),
    "a finished step isn't run again": Case(["done before"], [], [], state("success"), None, stands(state("success"))),
    "a finished step runs again when a file it was given changed": Case(
        [NEW], ["good"], [("", STARTED)], state("success"), "good\n", stands(state("success", doc="older"))
    ),
    "a step of other inputs starts over": Case(
        [NEW],
        ["good"],
        [("", STARTED)],
        state("success"),
        "good\n",
        stands(state("success") | {"inputs": {"doc": "other.md", "notes": ""}}),
    ),
    "an answer goes to the session that asked": Case(
        [KEPT],
        ["good"],
        [("old", "\n".join(TOLD))],
        state("success", session="old", asked=TOLD),
        "good\n",
        WAITS | ANSWERED,
    ),
    "an answer whose session is gone goes to a new one, with the question": Case(
        [NEW],
        [GONE, "good"],
        [("old", "\n".join(TOLD)), ("", "\n".join([STARTED, "", "Already asked and answered:", *TOLD]))],
        state("success", asked=TOLD),
        "good\n",
        WAITS | ANSWERED,
    ),
}

FAILS = {
    "the fixes run out": Case(
        [NEW, BAD, NEW, BAD, NEW, BAD],
        ["bad", "bad", "bad"],
        [("", STARTED), ("new", FIX), ("new", FIX)],
        state("failed"),
        "bad\n",
        result=Result.FAILED,
    ),
    "a reply of only questions waits for the owner": Case(
        [NEW, ASKED, HOW],
        [ASKED],
        [("", STARTED)],
        state("waiting", questions=[ASKED]),
        f"{ASKED}\n",
        result=Result.WAITING,
    ),
    "a waiting step with no answer starts nothing": Case(
        [ASKED, HOW],
        state=state("waiting", session="old", questions=[ASKED]),
        files=WAITS,
        result=Result.WAITING,
    ),
    "answers that aren't JSON": Case(
        [ASKED, "ROOT/out/r.md.answers.json isn't JSON: Expecting value, line 1"],
        state=state("waiting", session="old", questions=[ASKED]),
        files=WAITS | {"out/r.md.answers.json": "drop it"},
        result=Result.WAITING,
    ),
    "a second round of questions doesn't take the first round's answers": Case(
        [KEPT, "Q1: And the type? Pick: fix", HOW],
        ["Q1: And the type? Pick: fix"],
        [("old", "\n".join(TOLD))],
        state("waiting", session="old", questions=["Q1: And the type? Pick: fix"], asked=TOLD),
        "Q1: And the type? Pick: fix\n",
        WAITS | ANSWERED,
        result=Result.WAITING,
    ),
    "the session to answer ends badly, and the step still waits": Case(
        ["claude: usage limit"],
        [["usage limit", 1]],
        [("old", "\n".join(TOLD))],
        state("waiting", session="old", questions=[ASKED]),
        files=WAITS | ANSWERED,
        result=Result.BROKE,
    ),
    "the reply names a missing input": Case(
        [NEW, "Missing: doc: a title"],
        ["Missing: doc: a title"],
        [("", STARTED)],
        reply="Missing: doc: a title\n",
        result=Result.MISSING,
    ),
    "claude gives no reply": Case(["claude: no reply, exit 0"], [""], [("", STARTED)], result=Result.BROKE),
    "an input isn't given": Case(
        ["Missing: notes: give notes=<value>, or notes= for none"], given=["doc=doc.md"], result=Result.MISSING
    ),
    "a pair that isn't one, and a name that is no input": Case(
        ["'doc' isn't <input>=<value>", "'cap' isn't an input: doc, notes"],
        given=["doc", "cap=4"],
        result=Result.BROKE,
    ),
    "the skill isn't there": Case(
        ["ROOT/plugin/skills/nope/SKILL.md: can't be read: No such file or directory"],
        skill="nope",
        result=Result.BROKE,
    ),
    "claude isn't installed": Case(["claude isn't on PATH"], path="nowhere", result=Result.BROKE),
    "the frontmatter isn't YAML": Case(
        ["ROOT/plugin/skills/name-it/SKILL.md: its frontmatter isn't YAML"],
        files={"plugin/skills/name-it/SKILL.md": "---\nmodel: [\n---\n"},
        result=Result.BROKE,
    ),
    "the frontmatter names no inputs, model or effort": Case(
        ["ROOT/plugin/skills/name-it/SKILL.md: its frontmatter has no arguments, model, effort"],
        files={"plugin/skills/name-it/SKILL.md": "# Name it\n"},
        result=Result.BROKE,
    ),
    "the skill has two checks": Case(
        ["ROOT/plugin/skills/name-it has more than one check: check_a.py, check_name.py"],
        files={"plugin/skills/name-it/scripts/check_a.py": ""},
        result=Result.BROKE,
    ),
    "the check can't start": Case(
        [NEW, "ROOT/plugin/skills/name-it/scripts/check_name.py: couldn't start: No such file or directory"],
        ["good"],
        [("", STARTED)],
        reply="good\n",
        files={"plugin/skills/name-it/scripts/check_name.py": "#!/nowhere/python\n"},
        result=Result.BROKE,
    ),
}


def write(root: Path, files: dict[str, str]) -> None:
    """Write a case's files under its folder, each one runnable."""
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        path.chmod(0o755)


def left(root: Path) -> tuple[list[Any], dict[str, Any] | None, str | None]:
    """Read what a run left: claude's calls, the state and the reply."""
    calls, kept, reply = root / "bin" / "calls", root / "out" / "r.md.state.json", root / "out" / "r.md"
    return (
        [json.loads(line) for line in calls.read_text(encoding="utf-8").splitlines()],
        json.loads(kept.read_text(encoding="utf-8")) if kept.is_file() else None,
        reply.read_text(encoding="utf-8") if reply.is_file() else None,
    )


class TestRun(unittest.TestCase):
    """run() takes one step on from where it stands, prints each line, and keeps where it got to."""

    def test_run_succeeds(self) -> None:
        """The step is done: the reply, the state and what claude was asked are as the case says."""
        for name, case in SUCCEEDS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()
                write(root, PLUGIN | {"bin/claude": CLAUDE, "bin/calls": "", "bin/replies": json.dumps(case.replies)})
                write(root, case.files)
                printed: list[str] = []

                # Act
                with contextlib.chdir(root), mock.patch.dict(os.environ, {"PATH": f"{root}/{case.path}"}):
                    result = run_skill.run(Path(case.plugin), case.skill, case.given, Path("out/r.md"), printed.append)

                # Assert
                self.assertEqual((printed, result, left(root)), (case.lines(root), case.result, case.leaves(root)))

    def test_run_fails(self) -> None:
        """The step stops: the lines say why, and what an earlier run kept is still there."""
        for name, case in FAILS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder).resolve()
                write(root, PLUGIN | {"bin/claude": CLAUDE, "bin/calls": "", "bin/replies": json.dumps(case.replies)})
                write(root, case.files)
                printed: list[str] = []

                # Act
                with contextlib.chdir(root), mock.patch.dict(os.environ, {"PATH": f"{root}/{case.path}"}):
                    result = run_skill.run(Path(case.plugin), case.skill, case.given, Path("out/r.md"), printed.append)

                # Assert
                self.assertEqual((printed, result, left(root)), (case.lines(root), case.result, case.leaves(root)))

    def test_run_fails_with_another_run_going(self) -> None:
        """A step whose lock is held starts nothing."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            root = Path(folder).resolve()
            write(root, PLUGIN | {"bin/claude": CLAUDE, "bin/calls": "", "out/r.md.lock": ""})
            printed: list[str] = []

            # Act
            with (
                (root / "out" / "r.md.lock").open("w", encoding="utf-8") as lock,
                contextlib.chdir(root),
                mock.patch.dict(os.environ, {"PATH": f"{root}/bin"}),
            ):
                fcntl.flock(lock, fcntl.LOCK_EX)
                result = run_skill.run(Path("plugin"), "name-it", GIVEN, Path("out/r.md"), printed.append)

            # Assert
            self.assertEqual(
                (printed, result, left(root)),
                ([f"{root}/out/r.md: another run of this step is going"], Result.BROKE, ([], None, None)),
            )


class TestMain(unittest.TestCase):
    """main() runs the step named on the command line and prints the run's lines."""

    def test_main_succeeds(self) -> None:
        """The lines print, the result last, and the exit code is the result's."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            root = Path(folder).resolve()
            write(root, PLUGIN | {"bin/claude": CLAUDE, "bin/calls": "", "bin/replies": '["good"]'})
            printed = io.StringIO()

            # Act
            with (
                contextlib.chdir(root),
                mock.patch.dict(os.environ, {"PATH": f"{root}/bin"}),
                contextlib.redirect_stdout(printed),
            ):
                code = run_skill.main(["plugin", "name-it", "--reply", "out/r.md", *GIVEN])

            # Assert
            self.assertEqual((code, printed.getvalue()), (0, f"{NEW}\nrun-skill: success\n"))


if __name__ == "__main__":
    unittest.main()
