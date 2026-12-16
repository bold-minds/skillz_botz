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
from typing import Any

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


def lines(output: list[str]) -> Broken:
    """Find what is wrong with the finished lines: their order, their answers and their `Open:`."""
    found: Broken = []
    places = [category(line) for line in output]
    in_order = None not in places and places == sorted(place for place in places if place is not None)
    if not in_order or places.count(0) > 1 or places.count(2) > 1 or places.count(3) != 1:
        found.append(("finished-lines", "reply"))
    answers = [line for line in output if ANY_Q.fullmatch(line)]
    if not all(ANSWER.fullmatch(line) for line in answers):
        found.append(("answer-lines", "reply"))
    answered = {line.partition(":")[0] for line in answers}
    opened = [match for line in output if (match := OPEN.fullmatch(line))]
    if any(not OPEN_IDS.fullmatch(match[1]) or answered & set(match[1].split(", ")) for match in opened):
        found.append(("open-lines", opened[0][0]))
    return found


def read(path: Path) -> Any:  # ruff: ignore[any-type]: whatever JSON the file holds
    """Read a JSON file; none when it can't be read."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None


def entries_in(path: Path) -> list[dict[str, str]] | None:
    """Read a list of entries; none when the file holds anything else."""
    held = read(path)
    return held if isinstance(held, list) and all(isinstance(each, dict) for each in held) else None


def newest(words: Path, step: str) -> Path | None:
    """Find the newest `pages/<step>-<n>.json` beside words.json."""
    found = re.compile(rf"{re.escape(step)}-(\d+)\.json")
    paths = (words.parent / "pages").glob("*.json")
    return max(((int(match[1]), path) for path in paths if (match := found.fullmatch(path.name))), default=(0, None))[1]


def kept(output: list[str], words: Path, step: str) -> Broken:
    """Find what is wrong with the entries written for this reply, and the ids it names."""
    found: Broken = []
    path = newest(words, step)
    entries = entries_in(path) if path else None
    held = entries_in(words) or []
    if entries is None and (path or any(KEPT.fullmatch(line) for line in output)):
        found.append(("entries-kept", path or "pages"))
    if any(entry.get("where") not in WHERE for entry in entries or []):
        found.append(("entry-where", path))
    alike = [{key: each.get(key) for key in SIX} for each in held]
    if any({key: entry.get(key) for key in SIX} | {"step": step} not in alike for entry in entries or []):
        found.append(("entries-kept", path))
    named = [name for line in output if line.startswith(("Kept:", "Approved:")) for name in re.findall(r"W\d+", line)]
    if not {*named} <= {each.get("id") for each in held}:
        found.append(("ids-in-words", "reply"))
    return found


def answers(output: list[str], words: Path, step: str, questions: Path) -> Broken:
    """Find a question whose answer, or whose silence, the reply doesn't give as it is in words.json."""
    asked = (read(questions) or {}).get("questions", [])
    said = {
        each["about"]: each["words"]
        for each in entries_in(words) or []
        if each.get("kind") == "answer" and each["step"] == step
    }
    last = {each["id"]: said.get(f"{each['question']} Pick: {each['pick']}") for each in asked}  # none when silent
    opened = next((match[1].split(", ") for line in output if (match := OPEN.fullmatch(line))), [])
    given = [line.split(": ", 1) for line in output if ANSWER.fullmatch(line)]
    # on one line, with what the owner said instead after it or not
    right = [
        f"{' '.join(text.split())}: ".startswith(f"{' '.join((last.get(n) or ':').split())}: ") for n, text in given
    ]
    silent = [number for number, answer in last.items() if answer is None]
    return [] if all(right) and sorted(opened) == sorted(silent) else [("answers-kept", "reply")]


def approval(output: list[str], words: Path, step: str, approve: str | None) -> Broken:
    """Find what is wrong with the last line: whether an approval was asked, was of a version shown, and stands."""
    found: Broken = []
    pages = read(words.parent / "pages.json")
    try:
        shown = [each for page in pages[step]["pages"].values() for each in page["shown"]]
        is_read = datetime.fromisoformat(pages[step]["read"]) >= max(
            datetime.fromisoformat(each["at"]) for each in shown
        )
    except ValueError, KeyError, TypeError, AttributeError:
        shown, is_read = [], False
    if not is_read:
        found.append(("read-kept", "pages.json"))
    last = output[-1]
    if (last == "No approval asked") != (approve is None):
        found.append(("approval-line", last))
    if approve is None:
        return found
    versions = [each.get("version") for each in entries_in(words) or [] if last == f"Approved: {each.get('id')}"]
    if not {*versions} <= {each.get("approve") for each in shown}:
        found.append(("approval-shown", last))
    command = shutil.which("words")
    if command is None:
        return [*found, ("words-there", "words")]
    run = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]: PATH's `words`
        [command, "approved", str(words), "--step", step, *approve.split()], capture_output=True, text=True, check=False
    )
    stands = run.stdout.strip()
    if last != stands and "Approved: " in {last[:10], stands[:10]}:
        found.append(("approval-stands", last))
    return found


def broken(output: list[str], asks: list[str], inputs: dict[str, str]) -> Broken:
    """Find each rule the reply breaks: its id, and where."""
    said = [line for line in asks if ANSWER.fullmatch(line)]  # an answer whose notes hold ` Pick: ` is no question
    asks = [line for line in asks if line not in said]
    place = next((n for n, line in enumerate(output) if (category(line) or 0) > 1), len(output))
    output = [*output[:place], *said, *output[place:]]
    finished = any(is_finished(line) for line in output)
    found = form(output, asks) + (lines(output) if finished else [])
    if "words" not in inputs or "step" not in inputs:
        return found
    words, step = Path(inputs["words"]), inputs["step"]
    if (words.parent / "open-review.json").exists():
        found.append(("no-open-file", "open-review.json"))
    found += kept(output, words, step)
    if finished and "questions" in inputs:
        found += answers(output, words, step, Path(inputs["questions"]))
    return found + (approval(output, words, step, inputs.get("approve")) if finished else [])


if __name__ == "__main__":
    sys.exit(skill_check.main(__file__, broken))
