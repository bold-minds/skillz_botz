#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["pyyaml==6.0.3"]
# ///
"""Run one skill of a workflow in its own Claude session, verify its reply, and say whether the step is done.

Usage (bin/run-skill runs this file; the first line runs it through uv, which fetches the pinned Python and pyyaml):
    run-skill <plugin folder> <skill> --reply <file> [<input>=<value> ...]

The skill is <plugin folder>/skills/<skill>/SKILL.md. Its frontmatter names its inputs (`arguments`), its `model` and
its `effort`. Give every input; `<input>=` with no value says there is none. The skill works in the folder this is run
from.

Claude's reply lands in the reply file. The skill's check, its one scripts/check_*.py, gets that file and the inputs;
when it fails, its lines go back to the same session to fix, config/run.json's `fix_rounds` times. A skill with no
check is done when it replies.

The reply file names the step: one path for one skill, one set of inputs and one round. Beside it are kept
`<reply>.state.json`, where the step stands, and `<reply>.lock`, held while this run or the Claude it started is alive.
A finished step isn't run again until an input changes, or the contents of a file an input names.

A reply of only `Q<n>: <question>` lines stops the step for the owner. Waiting costs nothing. The next run after the
answers are in `<reply>.answers.json`, as `{"Q1": "<answer>"}`, hands them to the same session.

Prints each line as it happens, then one last line, and exits by it:
    run-skill: success   0  the reply passed its check, on this run or an earlier one
    run-skill: failed    1  the check still fails after the fixes
    run-skill: broke     2  the step couldn't run, or its session ended badly
    run-skill: missing   3  an input is missing
    run-skill: waiting   4  the owner's answer is needed
"""

import argparse
import enum
import fcntl
import hashlib
import json
import re
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]: runs claude and the skill's own check, never a shell
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

if TYPE_CHECKING:
    from collections.abc import Callable

SETTINGS: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parent / "config" / "run.json").read_text(encoding="utf-8")
)
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---(?:\n|\Z)", re.DOTALL)
QUESTION = re.compile(r"Q\d+: \S.*")
MISSING = re.compile(r"Missing: \S.*")
GONE = "No conversation found"  # what claude says when the session to resume isn't there


class Result(enum.IntEnum):
    """How a step ends; its value is the exit code."""

    SUCCESS = 0
    FAILED = 1
    BROKE = 2
    MISSING = 3
    WAITING = 4


class StopError(Exception):
    """The step stops short of success: its result, then the lines that say why."""

    def __init__(self, result: Result, *lines: str) -> None:
        """Keep the result and its lines."""
        super().__init__(result, *lines)
        self.result, self.lines = result, lines


@dataclass
class Step:
    """One skill of a workflow, ready to run: what starts it, what checks it, and where its reply goes."""

    command: str  # what starts it: /<plugin>:<skill>
    plugin: Path
    inputs: dict[str, str]
    model: str
    effort: str
    check: Path | None
    reply: Path
    claude: str
    say: Callable[[str], None]
    lock: int = -1  # the lock file's descriptor, once it is held

    def beside(self, ending: str) -> Path:
        """Name a file kept beside the reply file."""
        return self.reply.with_name(self.reply.name + ending)

    def files(self) -> dict[str, str]:
        """Hash each file an input names, so a change in one is seen."""
        paths = {name: Path(value) for name, value in self.inputs.items()}
        return {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in paths.items() if path.is_file()}

    def save(self, result: Result, **state: object) -> None:
        """Keep where the step stands, the whole file or none of it."""
        state |= {"command": self.command, "inputs": self.inputs, "files": self.files(), "result": result.name.lower()}
        new = self.beside(".state.new")
        new.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        new.replace(self.beside(".state.json"))


def frontmatter(path: Path) -> dict[str, Any]:
    """Read a SKILL.md's frontmatter.

    Raises:
        StopError: It can't be read, or doesn't give the skill's inputs, model and effort.

    """
    try:
        found = FRONTMATTER.match(path.read_text(encoding="utf-8"))
        fields = yaml.safe_load(found[1]) if found else {}
    except OSError as error:
        raise StopError(Result.BROKE, f"{path}: can't be read: {error.strerror}") from error
    except yaml.YAMLError as error:
        raise StopError(Result.BROKE, f"{path}: its frontmatter isn't YAML") from error
    lacking = [name for name in ("arguments", "model", "effort") if name not in fields]
    if lacking:
        raise StopError(Result.BROKE, f"{path}: its frontmatter has no {', '.join(lacking)}")
    return fields


def match_inputs(names: list[str], given: list[str]) -> dict[str, str]:
    """Match `<input>=<value>` pairs to the skill's inputs, in the skill's order.

    Raises:
        StopError: A pair isn't one, or names no input; or an input isn't given.

    """
    pairs = [pair.partition("=") for pair in given]
    wrong = [f"{name!r} isn't <input>=<value>" for name, sep, _ in pairs if not sep]
    wrong += [f"{name!r} isn't an input: {', '.join(names)}" for name, sep, _ in pairs if sep and name not in names]
    if wrong:
        raise StopError(Result.BROKE, *wrong)
    found = {name: value for name, _, value in pairs}
    missing = [f"Missing: {name}: give {name}=<value>, or {name}= for none" for name in names if name not in found]
    if missing:
        raise StopError(Result.MISSING, *missing)
    return {name: found[name] for name in names}


def load(plugin: Path, skill: str, given: list[str], reply: Path, say: Callable[[str], None]) -> Step:
    """Make the step from the skill, the inputs given and the reply file's path.

    Raises:
        StopError: The skill, its inputs or claude isn't as a step needs it.

    """
    folder = plugin / "skills" / skill
    fields = frontmatter(folder / "SKILL.md")
    names = fields["arguments"]
    inputs = match_inputs(names.split() if isinstance(names, str) else names, given)
    checks = sorted((folder / "scripts").glob("check_*.py"))
    if len(checks) > 1:
        raise StopError(Result.BROKE, f"{folder} has more than one check: {', '.join(path.name for path in checks)}")
    claude = shutil.which("claude")
    if claude is None:
        raise StopError(Result.BROKE, "claude isn't on PATH")
    manifest = plugin / ".claude-plugin" / "plugin.json"
    plugin_name = json.loads(manifest.read_text(encoding="utf-8"))["name"] if manifest.is_file() else plugin.name
    return Step(
        command=f"/{plugin_name}:{skill}",
        plugin=plugin,
        inputs=inputs,
        model=str(fields["model"]),
        effort=str(fields["effort"]),
        check=next(iter(checks), None),
        reply=reply,
        claude=claude,
        say=say,
    )


def ask(step: Step, prompt: str, session: str = "") -> tuple[str, str]:
    """Hand Claude a prompt, in the session named or a new one; gives the session and the reply.

    Raises:
        StopError: The session ended badly, or with no reply.

    """
    args = [step.claude, "-p", "--output-format", "json", "--model", step.model, "--effort", step.effort]
    args += ["--resume", session] if session else []
    args += ["--plugin-dir", str(step.plugin), "--permission-mode", SETTINGS["permission_mode"]]
    args += ["--allowedTools", *SETTINGS["allowed_tools"]]
    # claude is the resolved binary. It holds the lock too, so a step isn't started twice when only its runner died.
    proc = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        args, input=prompt, capture_output=True, text=True, errors="replace", check=False, pass_fds=[step.lock]
    )
    try:
        said = json.loads(proc.stdout)
    except json.JSONDecodeError:
        said = {}
    reply = str(said.get("result") or "").strip()
    if proc.returncode or said.get("is_error") or not reply:
        why = proc.stderr.strip() or reply or f"no reply, exit {proc.returncode}"
        raise StopError(Result.BROKE, f"claude: {why}")
    step.say(f"session {said['session_id']}: {', '.join(said['modelUsage'])}, ${said['total_cost_usd']:.3f}")
    return said["session_id"], reply


def start(step: Step, asked: list[str]) -> tuple[str, str]:
    """Start the skill by name in a new session, with its inputs and what the owner already answered."""
    lines = [step.command, *(f"- {name}: {value}" for name, value in step.inputs.items())]
    lines += ["", "Already asked and answered:", *asked] if asked else []
    return ask(step, "\n".join(lines))


def answers(step: Step, questions: list[str]) -> list[str]:
    """Read the owner's answers, each under its question.

    Raises:
        StopError: The step waits: an answer isn't there.

    """
    path = step.beside(".answers.json")
    try:
        given = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except json.JSONDecodeError as error:
        raise StopError(Result.WAITING, *questions, f"{path} isn't JSON: {error.msg}, line {error.lineno}") from error
    ids = [question.partition(":")[0] for question in questions]
    left = [name for name in ids if not given.get(name)]
    if left:
        how = f'as {{"{left[0]}": "<answer>"}}, then run this again'
        raise StopError(Result.WAITING, *questions, f"Put the answer to {', '.join(left)} in {path}, {how}")
    return [
        line for question, name in zip(questions, ids, strict=True) for line in (question, f"Answer: {given[name]}")
    ]


def verify(step: Step) -> list[str]:
    """Run the skill's check on the reply file; gives its lines when it fails, none when it passes.

    Raises:
        StopError: The check can't start.

    """
    if step.check is None:
        return []
    given = [f"{name}={value}" for name, value in step.inputs.items()]
    try:
        # the skill's own check, never through a shell
        proc = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
            [step.check, step.reply, *given], capture_output=True, text=True, errors="replace", check=False
        )
    except OSError as error:
        raise StopError(Result.BROKE, f"{step.check}: couldn't start: {error.strerror}") from error
    lines = (proc.stdout + proc.stderr).strip().splitlines() or [f"{step.check.name}: exit {proc.returncode}"]
    return lines if proc.returncode else []


def settle(step: Step, session: str, reply: str, asked: list[str]) -> None:
    """Save the reply and check it, handing each failure back to its session until it passes.

    Raises:
        StopError: The reply names a missing input or asks the owner, or the fixes ran out.

    """
    for left in range(SETTINGS["fix_rounds"], -1, -1):
        step.reply.write_text(f"{reply}\n", encoding="utf-8")
        lines = [line.strip() for line in reply.splitlines() if line.strip()]
        questions = [line for line in lines if QUESTION.fullmatch(line)]
        missing = [line for line in lines if MISSING.fullmatch(line)]
        if missing and len(missing) + len(questions) == len(lines):
            raise StopError(Result.MISSING, *lines)
        if len(questions) == len(lines):
            step.beside(".answers.json").unlink(missing_ok=True)  # an earlier round's, so it can't answer this one
            step.save(Result.WAITING, session=session, questions=questions, asked=asked)
            answers(step, questions)  # stops the step, saying where the answers go
        broken = verify(step)
        for line in broken or questions:
            step.say(line)
        if not broken:
            step.save(Result.SUCCESS, session=session, asked=asked)
            return
        if left:
            told = [*broken, "Fix these, then reply again as `## Out` says."]
            session, reply = ask(step, "\n".join(told), session)
    step.save(Result.FAILED, session=session, asked=asked)
    raise StopError(Result.FAILED)


def work(step: Step) -> None:
    """Take the step on from where it stands: nothing when it is done, its answers when it waits, else a new start.

    Raises:
        StopError: The step stops short of success.

    """
    path = step.beside(".state.json")
    state: dict[str, Any] = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if (state.get("command"), state.get("inputs")) != (step.command, step.inputs):
        state = {"result": "", "asked": []}
    asked = state["asked"]
    if state["result"] == "success" and state["files"] == step.files():
        step.say("done before")
        return
    if state["result"] != "waiting":
        settle(step, *start(step, asked), asked)
        return
    told = answers(step, state["questions"])
    asked = [*asked, *told]
    try:
        session, reply = ask(step, "\n".join(told), state["session"])
    except StopError as stop:
        if GONE not in stop.lines[0]:
            raise
        session, reply = start(step, asked)
    settle(step, session, reply, asked)


def alone(step: Step) -> None:
    """Do the step's work while holding its lock, so two runs never share one step.

    Raises:
        StopError: Another run holds the lock, or the step stops short of success.

    """
    step.reply.parent.mkdir(parents=True, exist_ok=True)
    with step.beside(".lock").open("w", encoding="utf-8") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise StopError(Result.BROKE, f"{step.reply}: another run of this step is going") from error
        step.lock = lock.fileno()
        work(step)


def run(plugin: Path, skill: str, given: list[str], reply: Path, say: Callable[[str], None]) -> Result:
    """Run a plugin's skill as one step in the current folder, printing each line through `say`; gives its result."""
    try:
        alone(load(plugin.resolve(), skill, given, reply.resolve(), say))
    except StopError as stop:
        for line in stop.lines:
            say(line)
        return stop.result
    return Result.SUCCESS


def main(argv: list[str] | None = None) -> int:
    """Run the step named on the command line, printing each line as it happens; its result gives the exit code."""
    parser = argparse.ArgumentParser(prog="run-skill", description="Run one skill of a workflow and verify its reply.")
    parser.add_argument("plugin", type=Path, help="the plugin's folder")
    parser.add_argument("skill", help="the skill's folder under the plugin's skills")
    parser.add_argument("inputs", nargs="*", help="<input>=<value> for each input the skill names")
    parser.add_argument("--reply", type=Path, required=True, help="the file the skill's reply lands in")
    args = parser.parse_intermixed_args(argv)

    def say(line: str) -> None:
        sys.stdout.write(f"{line}\n")
        sys.stdout.flush()

    result = run(args.plugin, args.skill, args.inputs, args.reply, say)
    say(f"run-skill: {result.name.lower()}")
    return result


if __name__ == "__main__":
    sys.exit(main())
