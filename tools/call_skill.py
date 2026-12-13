#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["jsonschema==4.26.0"]
# ///
"""Run a skill's steps in order, from its skill.json: scripts decide, Claude does only the judgment steps.

Usage (the first line runs it through uv, which fetches the pinned Python and jsonschema):
    call_skill.py <skill folder> [<input>=<path> ...]

skill.json must match config/skill.schema.json beside this script; config/run.json holds the defaults. A step's `cmd`
may name `{skill}` (the skill's folder) and `{<input>}` for each input. Steps run in the folder this is run from.

- A script step runs its command: exit 0 is success, anything else fail. Its `status` entries say what follows: an
  action (a script, or Claude given a work file) and, with `retry`, the script again after it, up to that many times.
  With no entry, success goes on and fail stops the run. A Claude action on fail gets the script's lines, in the same
  session when that work file already ran.
- A Claude step runs `claude -p` with the work file, on the step's model, effort and budget.

Prints a line per step and per action, the lines of each failing script, any `Q<n>: <question> Pick: <pick>` lines
from Claude's replies, then `call-skill: success` or `call-skill: fail at step <n>`. Exits 0 on success, else 1.
"""

import argparse
import json
import re
import shlex
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]: runs the skill's own scripts and claude, never a shell
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import jsonschema

HERE = Path(__file__).resolve().parent
SCHEMA = json.loads((HERE / "config" / "skill.schema.json").read_text(encoding="utf-8"))
DEFAULTS: dict[str, Any] = json.loads((HERE / "config" / "run.json").read_text(encoding="utf-8"))
PLACEHOLDER = re.compile(r"\{([a-z][a-z0-9_]*)\}")
QUESTION = re.compile(r"^Q\d+: .+ Pick: \S.*$", re.MULTILINE)


@dataclass
class Run:
    """One run of a skill: where it is, its inputs, and what it has done so far."""

    skill: Path
    values: dict[str, str]
    claude: str | None
    cwd: Path
    lines: list[str] = field(default_factory=list)
    sessions: dict[str, str] = field(default_factory=dict)
    claude_steps: dict[str, dict[str, Any]] = field(default_factory=dict)
    questions: list[str] = field(default_factory=list)

    def say(self, line: str) -> None:
        """Add a line to what the run prints."""
        self.lines.append(line)

    def fill(self, cmd: str, *, quote: bool = True) -> str:
        """Put the run's values in a command's placeholders.

        Returns:
            The command, each value quoted for the shell's word splitting unless quote is false.

        """
        return PLACEHOLDER.sub(lambda m: shlex.quote(self.values[m[1]]) if quote else self.values[m[1]], cmd)


def load(skill: Path) -> tuple[dict[str, Any], str]:
    """Read and validate a skill's skill.json.

    Returns:
        The workflow, and what is wrong with it; the second is empty when it can run.

    """
    path = skill / "skill.json"
    try:
        workflow = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        return {}, f"{path}: can't be read: {error.strerror}"
    except json.JSONDecodeError as error:
        return {}, f"{path}: isn't JSON: {error.msg}, line {error.lineno}"
    try:
        jsonschema.validate(workflow, SCHEMA)
    except jsonschema.ValidationError as error:
        where = "/".join(str(part) for part in error.absolute_path) or "top level"
        return {}, f"{path}: {where}: {error.message}"
    return workflow, ""


def commands(workflow: dict[str, Any]) -> list[str]:
    """List every command and work file the workflow names.

    Returns:
        Each step's and each status entry's cmd.

    """
    found = []
    for step in workflow["steps"]:
        found.append(step["cmd"])
        found += [entry["cmd"] for entry in step.get("status", [])]
    return found


def values(skill: Path, workflow: dict[str, Any], given: list[str]) -> tuple[dict[str, str], list[str]]:
    """Match the command line's `<input>=<path>` pairs to skill.json's inputs.

    Returns:
        The placeholder values, and the lines that stop the run: a pair that isn't `<input>=<path>` or names no
        input, a cmd placeholder that isn't an input, and a `Missing:` line for each input not given.

    """
    inputs = {entry["name"]: entry["must"] for entry in workflow["inputs"]}
    found = {"skill": str(skill)}
    problems = []
    for pair in given:
        name, sep, value = pair.partition("=")
        if not sep or not value:
            problems.append(f"call-skill: {pair!r} isn't <input>=<path>")
        elif name not in inputs:
            problems.append(f"call-skill: {name!r} isn't an input of {skill.name}: {', '.join(inputs) or 'none'}")
        else:
            found[name] = value
    named = {name for cmd in commands(workflow) for name in PLACEHOLDER.findall(cmd)} - {"skill"}
    problems += [
        f"call-skill: skill.json names {{{name}}}, which isn't an input" for name in sorted(named - set(inputs))
    ]
    problems += [f"Missing: {name}: {must}" for name, must in inputs.items() if name not in found]
    return found, problems


def run_script(run: Run, cmd: str) -> tuple[bool, list[str]]:
    """Run a script command in the run's folder.

    Returns:
        Whether it exited 0, and its output lines.

    """
    filled = run.fill(cmd)
    try:
        # the skill's own command from its skill.json, split into words, never through a shell
        proc = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
            shlex.split(filled), capture_output=True, text=True, cwd=run.cwd, check=False
        )
    except OSError as error:
        return False, [f"couldn't start: {error}"]
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip().splitlines()


def claude_args(run: Run, step: dict[str, Any], session: str | None) -> list[str]:
    """Build the headless claude command for a Claude step; the prompt goes on stdin.

    Returns:
        The argument list.

    """
    args = [str(run.claude), "-p", "--output-format", "json", "--model", step.get("model", DEFAULTS["model"])]
    if step.get("effort"):
        args += ["--effort", step["effort"]]
    if session:
        args += ["--resume", session]
    budget = step.get("budget_usd", DEFAULTS["budget_usd"])
    args += ["--max-budget-usd", f"{budget:.2f}", "--permission-mode", DEFAULTS["permission_mode"]]
    return [*args, "--allowedTools", *DEFAULTS["allowed_tools"]]


def run_claude(run: Run, step: dict[str, Any], fix: str = "") -> tuple[bool, str]:
    """Run Claude on a work file, or on a fix in the session that work file already ran in.

    Returns:
        Whether it finished, and the line saying how.

    """
    work = step["cmd"]
    if run.claude is None:
        return False, "claude isn't on PATH"
    session = run.sessions.get(work) if fix else None
    if session:
        prompt = fix
    else:
        text = (run.skill / work).read_text(encoding="utf-8")
        given = "".join(f"- {name}: {value}\n" for name, value in run.values.items())
        prompt = f"{run.fill(text, quote=False).rstrip()}\n\nInputs:\n{given}" + (f"\n{fix}" if fix else "")
    # claude is the resolved binary; the arguments are built here from skill.json and run.json
    proc = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        claude_args(run, step, session), input=prompt, capture_output=True, text=True, cwd=run.cwd, check=False
    )
    try:
        reply = json.loads(proc.stdout)
    except json.JSONDecodeError:
        reply = {}
    if proc.returncode != 0 or not isinstance(reply, dict) or not reply or reply.get("is_error"):
        reason = [*proc.stderr.strip().splitlines(), str(reply.get("subtype", "")) if isinstance(reply, dict) else ""]
        return False, f"claude failed: {next((r for r in reason if r), f'exit {proc.returncode}')}"
    run.sessions[work] = str(reply.get("session_id", ""))
    run.questions += [q for q in QUESTION.findall(str(reply.get("result", ""))) if q not in run.questions]
    model = ",".join(sorted(reply.get("modelUsage") or {})) or step.get("model", DEFAULTS["model"])
    cost = float(reply.get("total_cost_usd") or 0)
    return True, f"done, session {run.sessions[work]}; model {model}, ${cost:.3f}"


def act(run: Run, entry: dict[str, Any], cmd: str, lines: list[str]) -> bool:
    """Run one status entry's action: a script, or Claude on a work file given the failing script's lines.

    Returns:
        Whether the action finished.

    """
    if entry["action"] == "script":
        ok, out = run_script(run, entry["cmd"])
        run.say(f"  {entry['type']}: script {run.fill(entry['cmd'], quote=False)}: {'success' if ok else 'fail'}")
        run.lines += [f"    {line}" for line in ([] if ok else out)]
        return ok
    fix = DEFAULTS["fix_prompt"].format(cmd=run.fill(cmd, quote=False), lines="\n".join(lines)) if lines else ""
    step = run.claude_steps.get(entry["cmd"], {"cmd": entry["cmd"]})  # the model and budget its Claude step named
    ok, how = run_claude(run, step, fix)
    run.say(f"  {entry['type']}: claude {entry['cmd']}: {how}")
    return ok


def script_step(run: Run, step: dict[str, Any], number: int) -> bool:
    """Run a script step and what its status entries say follows.

    Returns:
        Whether the run goes on.

    """
    cmd = step["cmd"]
    on_success = [entry for entry in step.get("status", []) if entry["type"] == "success"]
    on_fail = [entry for entry in step.get("status", []) if entry["type"] == "fail"]
    retries = max((entry.get("retry", 0) for entry in on_fail), default=0)
    ok, lines = check(run, cmd, number)
    tries = 0
    while not ok:
        if not on_fail or (retries and tries == retries):  # nothing to do, or the retries are spent
            return False
        if not all(act(run, entry, cmd, lines) for entry in on_fail) or tries == retries:  # no retry: act once, stop
            return False
        tries += 1
        ok, lines = check(run, cmd, number)
    return all(act(run, entry, cmd, []) for entry in on_success)


def check(run: Run, cmd: str, number: int) -> tuple[bool, list[str]]:
    """Run a script step's command once and report it, with its lines when it fails.

    Returns:
        Whether it succeeded, and its output lines.

    """
    ok, lines = run_script(run, cmd)
    run.say(f"step {number} script: {run.fill(cmd, quote=False)}: {'success' if ok else 'fail'}")
    if not ok:
        run.lines += [f"  {line}" for line in lines]
    return ok, lines


def call(skill: Path, given: list[str], claude: str | None, cwd: Path) -> tuple[list[str], int]:
    """Run a skill's workflow.

    Returns:
        The printed lines and the exit code.

    """
    run = Run(skill.resolve(), {}, claude, cwd)
    workflow, error = load(run.skill)
    if error:
        return [f"call-skill: {error}", "call-skill: fail at step 0"], 1
    run.values, problems = values(run.skill, workflow, given)
    if problems:
        return [*problems, "call-skill: fail at step 0"], 1
    for number, step in enumerate(workflow["steps"], 1):
        if step["type"] == "claude":
            run.claude_steps[step["cmd"]] = step
            ok, how = run_claude(run, step)
            run.say(f"step {number} claude: {step['cmd']}: {how}")
        else:
            ok = script_step(run, step, number)
        if not ok:
            return [*run.lines, *run.questions, f"call-skill: fail at step {number}"], 1
    return [*run.lines, *run.questions, "call-skill: success"], 0


def main(argv: list[str] | None = None) -> int:
    """Run the skill named on the command line and print the lines.

    Returns:
        0 on success, else 1.

    """
    parser = argparse.ArgumentParser(description="Run a skill's steps in order, from its skill.json.")
    parser.add_argument("skill", type=Path, help="the skill's folder, holding skill.json")
    parser.add_argument("inputs", nargs="*", help="<input>=<path> for each input skill.json names")
    args = parser.parse_args(argv)
    lines, code = call(args.skill, args.inputs, shutil.which("claude"), Path.cwd())
    sys.stdout.write("".join(f"{line}\n" for line in lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
