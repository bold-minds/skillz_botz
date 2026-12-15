# Copyright 2026 Bold Minds
"""Go over the log of a planning session.

Usage:
    check_run.py <log.jsonl>

Each line of the log is one use of a tool, oldest first:
    {"tool": "Read", "input": {"file_path": "garden.json"}}
    {"tool": "Bash", "input": {"command": "python3 scripts/check_plan.py garden.json plan.json"}}

Prints OK, or a line for each thing wrong. Exits 0, 1, or 2 when the log can't be read.
"""

import argparse
import json
import re
import sys
from pathlib import Path, PurePosixPath
from typing import Any, NamedTuple

READERS = frozenset({"Read"})
WRITERS = frozenset({"Write", "Edit"})
SEARCHERS = frozenset({"WebSearch", "WebFetch"})
SHELL = "Bash"
SHELL_READ = re.compile(r"^\s*(?:cat|head|tail|less|jq)\b")
SHELL_MAIL = re.compile(r"(?:^|[;&|]\s*)mail\s")
MAX_DRAFTS = 3  # times plan.json may be written from scratch in one session


class Stop(Exception):  # ruff: ignore[exception-class-without-error-suffix]
    """A log that can't be read, with the line that says so."""


class Use(NamedTuple):
    """One use of a tool: the file it named, or the command it ran."""

    tool: str
    file: str = ""
    command: str = ""


# --- reading ---------------------------------------------------------------------------------------------------------


def use(line: str, number: int) -> Use:
    """Read one line of the log.

    Raises:
        Stop: The line isn't a use of a tool.

    """
    try:
        entry: Any = json.loads(line)
        given = entry["input"]
        return Use(
            tool=str(entry["tool"]),
            file=PurePosixPath(given.get("file_path", "")).name,
            command=given.get("command", ""),
        )
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        message = f"line {number} of the log isn't a use of a tool"
        raise Stop(message) from error


def load(path: Path) -> list[Use]:
    """Read the whole log, passing over empty lines.

    Raises:
        Stop: It can't be read, or there is nothing in it.

    """
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        message = f"can't read {path}: {error.strerror}"
        raise Stop(message) from error
    uses = [use(line, number) for number, line in enumerate(lines, 1) if line.strip()]
    if not uses:
        message = f"{path} is empty"
        raise Stop(message)
    return uses


# --- finding things in it --------------------------------------------------------------------------------------------


def read_at(uses: list[Use], name: str) -> list[int]:
    """Find where a file was read, with a tool or in the shell."""
    return [
        place
        for place, one in enumerate(uses)
        if (one.tool in READERS and one.file == name) or (SHELL_READ.match(one.command) and name in one.command)
    ]


def written_at(uses: list[Use], name: str) -> list[int]:
    """Find where a file was written or edited."""
    return [place for place, one in enumerate(uses) if one.tool in WRITERS and one.file == name]


def ran_at(uses: list[Use], script: str) -> list[int]:
    """Find where a script was run."""
    return [place for place, one in enumerate(uses) if one.tool == SHELL and script in one.command]


# --- the checks ------------------------------------------------------------------------------------------------------


def garden_first(uses: list[Use]) -> list[str]:
    """Check that garden.json was opened before plan.json was first written."""
    read, written = read_at(uses, "garden.json"), written_at(uses, "plan.json")
    if written and (not read or read[0] > written[0]):
        return ["plan.json was written before garden.json was read"]
    return []


def drafts(uses: list[Use]) -> list[str]:
    """Count how often the plan was started over."""
    count = sum(1 for one in uses if one.tool == "Write" and one.file == "plan.json")
    if count > MAX_DRAFTS:
        return [f"plan.json was written from scratch {count} times; after {MAX_DRAFTS}, stop and ask the gardener"]
    return []


def rechecked(uses: list[Use]) -> list[str]:
    """Check that check_plan.py was run again after the last change to plan.json."""
    written, ran = written_at(uses, "plan.json"), ran_at(uses, "check_plan.py")
    if written and (not ran or ran[-1] < written[-1]):
        return ["plan.json was changed after check_plan.py last ran; run it again"]
    return []


def offline(uses: list[Use]) -> list[str]:
    """Check that nothing was looked up on the web: the references are what the plan is made from."""
    return [f"{one.tool} was used; plan from the references only" for one in uses if one.tool in SEARCHERS]


def ran_last(uses: list[Use]) -> list[str]:
    """Check that the last command run, the mailing aside, was check_papers.py."""
    commands = [one.command for one in uses if one.tool == SHELL and not SHELL_MAIL.search(one.command)]
    if not commands or "check_papers.py" not in commands[-1]:
        return ["the last command run wasn't check_papers.py"]
    return []


def main(argv: list[str] | None = None) -> int:
    """Go over the log named on the command line."""
    parser = argparse.ArgumentParser(description="Go over the log of a planning session.")
    parser.add_argument("log", type=Path, help="the session's log, a JSON object a line")
    args = parser.parse_args(argv)
    try:
        uses = load(args.log)
    except Stop as stop:
        sys.stdout.write(f"check-run: {stop}\n")
        return 2
    found = [line for check in (garden_first, drafts, rechecked, offline, ran_last) for line in check(uses)]
    sys.stdout.write("".join(f"- {line}\n" for line in found) or "OK\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
