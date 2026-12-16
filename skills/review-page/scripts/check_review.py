#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["skill-check @ git+https://github.com/bold-minds/skillz_botz@5b044c2cd17bb2abbceed8d4e4b823b9da2fd2cd#subdirectory=skill_check"]
# ///
"""Check the reply of review-page, as the skill's `## Out` says it."""

import json
import re
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]: it runs `words`, to hold an approval to it
import sys
from datetime import datetime
from pathlib import Path

import skill_check

type Broken = list[tuple[str, object]]

WAIT = "Q1: Have you finished? Say so here when you have. Pick: finished"
PAGE = re.compile(r"Page: \S.*")
KEPT = re.compile(r"Kept: W\d+(?:, W\d+)*")
ANSWER = re.compile(r"Q\d+: (?:Agree|Disagree)(?::.*)?")
ANY_Q = re.compile(r"Q\d+:.*")
OPEN = re.compile(r"Open: (.*)")
OPEN_IDS = re.compile(r"Q\d+(?:, Q\d+)*")
APPROVAL = re.compile(r"Approved: (W\d+)|Not approved|Not approved: changed since shown|No approval asked")
WHERE = ("page", "whiteboard", "chat")
SIX = ("where", "step", "kind", "about", "version", "words")


def category(line: str) -> int | None:
    """Give a finished line's place in the order: Kept, answers, Open, approval; none when it is none of them."""
    if KEPT.fullmatch(line):
        return 0
    if ANY_Q.fullmatch(line):
        return 1
    if OPEN.fullmatch(line):
        return 2
    return 3 if APPROVAL.fullmatch(line) else None


def is_finished(line: str) -> bool:
    """Tell whether a line is one only a finished reply has."""
    return bool(KEPT.fullmatch(line) or ANSWER.fullmatch(line) or OPEN.fullmatch(line) or APPROVAL.fullmatch(line))


def form(output: list[str], asks: list[str]) -> Broken:
    """Find what is wrong with which of the four replies this is, and with a waiting or an asking one."""
    waiting = any(line.startswith("Page:") for line in output)
    finished = any(is_finished(line) for line in output)
    found: Broken = []
    if (output or not asks) and (waiting == finished or (finished and asks)):
        found.append(("reply-form", "reply"))
    if waiting and not finished and (not all(PAGE.fullmatch(line) for line in output) or asks != [WAIT]):
        found.append(("waiting-reply", "reply"))
    missing = [line for line in asks if line.startswith("Missing:")]
    if not output and missing and len(missing) != len(asks):
        found.append(("asking-reply", "reply"))
    return found


def lines(output: list[str], asks: list[str]) -> Broken:
    """Find what is wrong with the finished lines: their order, their answers and their `Open:`."""
    found: Broken = []
    if not any(is_finished(line) for line in output):
        return found
    places = [category(line) for line in output]
    if None in places or places != sorted(place for place in places if place is not None):
        found.append(("finished-lines", "reply"))
    if len([place for place in places if place == 0]) > 1 or places.count(2) > 1 or places.count(3) != 1:
        found.append(("finished-lines", "reply"))
    elif not APPROVAL.fullmatch(output[-1]):
        found.append(("finished-lines", output[-1]))
    answers = [line for line in output if ANY_Q.fullmatch(line)]
    if any(not ANSWER.fullmatch(line) for line in answers) or any(re.match(r"Q\d+: (Agree|Disagree)", a) for a in asks):
        found.append(("answer-lines", "reply"))
    found.extend(open_lines(output, answers))
    return found


def open_lines(output: list[str], answers: list[str]) -> Broken:
    """Find what is wrong with `Open:`: its form, and a question it names that has an answer."""
    answered = {line.partition(":")[0] for line in answers}
    for line in output:
        found = OPEN.fullmatch(line)
        if found and (not OPEN_IDS.fullmatch(found[1]) or answered & set(found[1].split(", "))):
            return [("open-lines", line)]
    return []


def newest(inputs: dict[str, str]) -> Path | None:
    """Find the newest `pages/<step>-<n>.json` beside words.json."""
    folder = Path(inputs["words"]).parent / "pages"
    found = re.compile(rf"{re.escape(inputs['step'])}-(\d+)\.json")
    numbered = [(int(match[1]), path) for path in folder.glob("*.json") if (match := found.fullmatch(path.name))]
    return max(numbered, default=(0, None))[1]


def read_list(path: Path) -> list[dict[str, str]] | None:
    """Read a JSON list of entries; none when it can't be read as one."""
    try:
        held = json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None
    ok = isinstance(held, list) and all(isinstance(each, dict) for each in held)
    return held if ok else None


def kept(output: list[str], inputs: dict[str, str]) -> Broken:
    """Find what is wrong with the entries written for this reply, and the ids it names."""
    if "words" not in inputs or "step" not in inputs:
        return []
    found: Broken = []
    wanted = any(KEPT.fullmatch(line) for line in output)
    path = newest(inputs)
    entries = read_list(path) if path else None
    words = read_list(Path(inputs["words"]))
    if (path is None and wanted) or (path is not None and entries is None):
        found.append(("entries-kept", path or "pages"))
    elif entries is not None:
        if any(entry.get("where") not in WHERE for entry in entries):
            found.append(("entry-where", path))
        alike = [{key: held.get(key) for key in SIX} for held in words or []]
        if any({key: entry.get(key) for key in SIX} not in alike for entry in entries):
            found.append(("entries-kept", path))
    ids = {held.get("id") for held in words or []}
    named = [name for line in output if line.startswith(("Kept:", "Approved:")) for name in re.findall(r"W\d+", line)]
    if any(name not in ids for name in named):
        found.append(("ids-in-words", "reply"))
    return found


def read_kept(output: list[str], inputs: dict[str, str]) -> Broken:
    """Find a finished reply whose step, in a `pages.json` that is there, wasn't read since it was last shown."""
    if "words" not in inputs or "step" not in inputs or not any(is_finished(line) for line in output):
        return []
    path = Path(inputs["words"]).parent / "pages.json"
    if not path.exists():
        return []
    try:
        step = json.loads(path.read_text(encoding="utf-8"))[inputs["step"]]
        shown = [datetime.fromisoformat(each["at"]) for page in step["pages"].values() for each in page["shown"]]
        is_read = datetime.fromisoformat(step["read"]) >= max(shown)
    except OSError, ValueError, KeyError, TypeError, AttributeError:
        is_read = False
    return [] if is_read else [("read-kept", path)]


def approval(output: list[str], inputs: dict[str, str]) -> Broken:
    """Find what is wrong with the approval line: whether it is asked, and whether it stands."""
    if "words" not in inputs or "step" not in inputs or not any(is_finished(line) for line in output):
        return []
    found: Broken = []
    last = output[-1]
    if (last == "No approval asked") != ("approve" not in inputs):
        found.append(("approval-line", last))
    held = APPROVAL.fullmatch(last)
    if held and held[1] and "approve" in inputs:
        command = shutil.which("words")
        if command is None:
            return [*found, ("words-there", "words")]
        run = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]: PATH's `words`
            [command, "approved", inputs["words"], "--step", inputs["step"], *inputs["approve"].split()],
            capture_output=True,
            text=True,
            check=False,
        )
        if run.stdout.strip() != f"Approved: {held[1]}":
            found.append(("approval-stands", held[1]))
    return found


def broken(output: list[str], asks: list[str], inputs: dict[str, str]) -> Broken:
    """Find each rule the reply breaks: its id, and where."""
    found = form(output, asks)
    if "words" in inputs and (Path(inputs["words"]).parent / "open-review.json").exists():
        found.append(("no-open-file", "open-review.json"))
    return [*found, *lines(output, asks), *kept(output, inputs), *read_kept(output, inputs), *approval(output, inputs)]


if __name__ == "__main__":
    sys.exit(skill_check.main(__file__, broken))
