#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["jsonschema==4.26.0"]
# ///
"""Run a skill's steps in order, from its skill.json. Scripts decide; Claude does only the judgment steps.

Usage (the first line runs it through uv, which fetches the pinned Python and jsonschema):
    call_skill.py <skill folder> [<input>=<path> ...]

skill.json must match config/skill.schema.json, next to this script, and config/run.json contains the settings. An
input with a `default` can be left out. A step's `cmd` can use `{skill}` (the skill's folder) and `{<input>}` for each
input as placeholders, and so can a work file. Steps run in the folder this script is run from.

- A script step runs its command: exit 0 is success, and anything else is a fail. If the step has a `fix`, a fail sends
  the script's output to Claude with that work file, in the session that work file already ran in if there is one, and
  then the script runs again. A round that doesn't bring the script's count, `FAILS: <n>`, to a new low uses up one
  `retry`; a new low gives them all back. Claude gets the first lines of the output, as many as run.json's
  `fix_lines`, plus the count.
- A Claude step runs `claude -p` with the work file, using run.json's model.

It prints each line as it happens: a line for each step and each fix, with each script's output under it. Then it
prints the `Q<n>: <question> Pick: <pick>` lines that each script (the first word of a `cmd`) printed when it last got
through, and finally `call-skill: success` or `call-skill: fail at step <n>`. It exits 0 on success, and 1 otherwise.
"""

import argparse
import itertools
import json
import math
import os
import re
import shlex
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]: runs the skill's own scripts and claude, never a shell
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import jsonschema

if TYPE_CHECKING:
    from collections.abc import Callable

HERE = Path(__file__).resolve().parent
SCHEMA = json.loads((HERE / "config" / "skill.schema.json").read_text(encoding="utf-8"))
DEFAULTS: dict[str, Any] = json.loads((HERE / "config" / "run.json").read_text(encoding="utf-8"))
PLACEHOLDER = re.compile(r"\{([a-z][a-z0-9_]*)\}")
QUESTION = re.compile(r"Q\d+: .+ Pick: \S.*")  # a line a script prints for the owner to answer
COUNT = re.compile(r"FAILS: (\d+)")  # the line a check prints to say how many rules are broken


@dataclass
class Run:
    """One run of a skill: its folder, its inputs, how it prints, and what it has done so far."""

    skill: Path
    values: dict[str, str]
    claude: str | None
    cwd: Path
    say: Callable[[str], None]
    sessions: dict[str, str] = field(default_factory=dict)
    questions: dict[str, list[str]] = field(default_factory=dict)  # by script, the questions from its latest run

    def fill(self, text: str, *, quote: bool = True) -> str:
        """Fill a command's or a work file's placeholders with the run's values; any other `{word}` is left as written.

        Each value is shell-quoted unless quote is false.
        """

        def value(match: re.Match[str]) -> str:
            if match[1] not in self.values:
                return match[0]
            return shlex.quote(self.values[match[1]]) if quote else self.values[match[1]]

        return PLACEHOLDER.sub(value, text)


def load(skill: Path) -> tuple[dict[str, Any], list[str]]:
    """Read and validate a skill's skill.json; return the workflow, and a line saying what is wrong with it, if any."""
    path = skill / "skill.json"
    try:
        workflow = json.loads(path.read_text(encoding="utf-8"))
        jsonschema.validate(workflow, SCHEMA)
    except OSError as error:
        return {}, [f"call-skill: {path}: can't be read: {error.strerror}"]
    except json.JSONDecodeError as error:
        return {}, [f"call-skill: {path}: isn't JSON: {error.msg}, line {error.lineno}"]
    except jsonschema.ValidationError as error:
        where = "/".join(str(part) for part in error.absolute_path) or "top level"
        return {}, [f"call-skill: {path}: {where}: {error.message}"]
    return workflow, []


def values(skill: Path, workflow: dict[str, Any], given: list[str]) -> tuple[dict[str, str], list[str]]:
    """Match the command line's `<input>=<path>` pairs to skill.json's inputs, and check that every step can run.

    Return the placeholder values, using an input's default when it isn't given, and the lines that stop the run: a work
    file that isn't in the skill, a cmd that uses a placeholder that isn't an input, a pair that isn't `<input>=<path>`,
    matches no input or is given twice, and a `Missing:` line for each input that has neither a value nor a default.
    """
    steps = workflow["steps"]
    inputs = {entry["name"]: entry for entry in workflow["inputs"]}
    scripts = [step["cmd"] for step in steps if step["type"] == "script"]
    works = [step["cmd"] for step in steps if step["type"] == "claude"]
    works += [step["fix"] for step in steps if "fix" in step]
    found = {"skill": str(skill)}
    problems = [f"call-skill: work file {work} isn't in {skill}" for work in works if not (skill / work).is_file()]
    for pair in given:
        name, sep, value = pair.partition("=")
        if not sep or not value:
            problems.append(f"call-skill: {pair!r} isn't <input>=<path>")
        elif name not in inputs:
            problems.append(f"call-skill: {name!r} isn't an input of {skill.name}: {', '.join(inputs) or 'none'}")
        elif name in found:
            problems.append(f"call-skill: input {name!r} is given twice")
        else:
            found[name] = value
    named = {name for cmd in scripts for name in PLACEHOLDER.findall(cmd)} - {"skill", *inputs}
    problems += [f"call-skill: skill.json uses {{{name}}}, which isn't an input" for name in sorted(named)]
    left = [entry for name, entry in inputs.items() if name not in found]
    problems += [f"Missing: {entry['name']}: {entry['must']}" for entry in left if "default" not in entry]
    if not problems:
        paths = {name: Path(value).resolve() for name, value in found.items()}
        found |= {entry["name"]: entry["default"].format_map(paths) for entry in left}
    return found, problems


def run_script(run: Run, cmd: str) -> tuple[bool, list[str]]:
    """Run a script command in the run's folder; return whether it exited 0, and its output lines."""
    try:
        # the skill's own command from its skill.json, split into words, never through a shell
        proc = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
            shlex.split(run.fill(cmd)), capture_output=True, text=True, errors="replace", cwd=run.cwd, check=False
        )
    except OSError as error:
        return False, [f"couldn't start: {error}"]
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip().splitlines()


def run_claude(run: Run, work: str, fix: str = "") -> tuple[bool, str]:
    """Run Claude on a work file. For a fix, resume the session that work file already ran in, if there is one.

    Return whether it finished, and a line saying how it went.
    """
    session = run.sessions.get(work) if fix else None
    work_text = run.fill((run.skill / work).read_text(encoding="utf-8"), quote=False).rstrip()
    if run.claude is None:
        return False, "claude isn't on PATH"
    given = "".join(f"- {name}: {value}\n" for name, value in run.values.items())
    prompt = fix if session else f"{work_text}\n\nInputs:\n{given}" + (f"\n{fix}" if fix else "")
    args = [run.claude, "-p", "--output-format", "json", "--model", DEFAULTS["model"]]
    args += ["--resume", session] if session else []
    args += ["--permission-mode", DEFAULTS["permission_mode"], "--allowedTools", *DEFAULTS["allowed_tools"]]
    # claude is the resolved binary; the arguments are built here from skill.json and run.json
    proc = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        args,
        input=prompt,
        capture_output=True,
        text=True,
        errors="replace",
        cwd=run.cwd,
        check=False,
        # a command that times out stops there; sent to the background, it would hold up the finished step for minutes
        env=os.environ | {"CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1"},
    )
    try:
        reply = json.loads(proc.stdout)
    except json.JSONDecodeError:
        reply = {}
    if proc.returncode != 0 or not isinstance(reply, dict) or not reply or reply.get("is_error"):
        reason = [*proc.stderr.strip().splitlines(), str(reply.get("subtype", "")) if isinstance(reply, dict) else ""]
        return False, f"claude failed: {next((r for r in reason if r), f'exit {proc.returncode}')}"
    run.sessions[work] = str(reply.get("session_id", ""))
    model = ",".join(sorted(reply.get("modelUsage") or {})) or DEFAULTS["model"]
    return True, f"done, session {run.sessions[work]}; model {model}, ${float(reply.get('total_cost_usd') or 0):.3f}"


def check(run: Run, cmd: str, number: int) -> tuple[bool, list[str]]:
    """Run a script step's command once and print it with its output; its question lines are saved for the end.

    They replace the questions it printed before, unless it fails and asks nothing. Return whether it succeeded, and its
    output lines.
    """
    ok, lines = run_script(run, cmd)
    run.say(f"step {number} script: {run.fill(cmd, quote=False)}: {'success' if ok else 'fail'}")
    if (asked := [line for line in lines if QUESTION.fullmatch(line)]) or ok:
        run.questions[shlex.split(cmd)[0]] = asked
    for line in lines:
        if not QUESTION.fullmatch(line):
            run.say(f"  {line}")
    return ok, lines


def failures(lines: list[str]) -> float:
    """Read how many rules a check says are broken, from its last count; infinity when it printed no count."""
    return next((int(found[1]) for line in reversed(lines) if (found := COUNT.fullmatch(line))), math.inf)


def step_runs(run: Run, step: dict[str, Any], number: int) -> bool:
    """Run one step: Claude on its work file, or a script and, while it fails, its fix. Return true if the run goes on.

    Each round uses up a retry, unless it brings the script's count to a new low, which gives back all the retries used
    so far. A count can only reach a new low a limited number of times, so the rounds always end.
    """
    if step["type"] == "claude":
        ok, how = run_claude(run, step["cmd"])
        run.say(f"step {number} claude: {step['cmd']}: {how}")
        return ok
    ok, lines = check(run, step["cmd"], number)
    retries = allowed = step.get("retry", 1) if "fix" in step else 0
    lowest = failures(lines)
    while retries and not ok:
        most = DEFAULTS["fix_lines"]
        told = "\n".join([*lines[:most], *filter(COUNT.fullmatch, lines[most:])]) or "(no output)"
        fix = DEFAULTS["fix_prompt"].format(cmd=run.fill(step["cmd"], quote=False), lines=told)
        fixed, how = run_claude(run, step["fix"], fix)
        run.say(f"  fix: claude {step['fix']}: {how}")
        if not fixed:
            return False
        ok, lines = check(run, step["cmd"], number)
        now = failures(lines)
        retries = allowed if now < lowest else retries - 1
        lowest = min(now, lowest)
    return ok


def call(skill: Path, given: list[str], claude: str | None, cwd: Path, say: Callable[[str], None]) -> int:
    """Run a skill's workflow, printing each line through `say` as it happens; return 0 if every step passed, else 1."""
    run = Run(skill.resolve(), {}, claude, cwd, say)
    workflow, problems = load(run.skill)
    if not problems:
        run.values, problems = values(run.skill, workflow, given)
    for line in problems:
        say(line)
    stopped = 0 if problems else None
    for number, step in enumerate([] if problems else workflow["steps"], 1):
        if not step_runs(run, step, number):
            stopped = number
            break
    for question in itertools.chain(*run.questions.values()):
        say(question)
    say("call-skill: success" if stopped is None else f"call-skill: fail at step {stopped}")
    return int(stopped is not None)


def main(argv: list[str] | None = None) -> int:
    """Run the skill given on the command line, printing each line as it happens; return 0 on success, else 1."""
    parser = argparse.ArgumentParser(description="Run a skill's steps in order, from its skill.json.")
    parser.add_argument("skill", type=Path, help="the skill's folder, which contains skill.json")
    parser.add_argument("inputs", nargs="*", help="<input>=<path> for each input listed in skill.json")
    args = parser.parse_args(argv)

    def say(line: str) -> None:
        sys.stdout.write(f"{line}\n")
        sys.stdout.flush()

    return call(args.skill, args.inputs, shutil.which("claude"), Path.cwd(), say)


if __name__ == "__main__":
    sys.exit(main())
