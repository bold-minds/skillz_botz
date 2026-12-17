#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["jsonschema==4.26.0", "skill-check @ git+https://github.com/bold-minds/skillz_botz@0c926ec54ec7a42676c9a7aed18299c0e35198a2#subdirectory=skill_check"]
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

import jsonschema
import skill_check

type Broken = list[tuple[str, object]]

WAIT = "Q1: Say here what you think, and when you are done. Pick: done"
PAGE = re.compile(r"Page: \S.*")
LINK = re.compile(r"[a-z][a-z0-9+.-]*://\S+")
ANSWER = re.compile(r"Q\d+: (?:Agree|Disagree)(?::.*)?")
OPEN = re.compile(r"Open: (.*)")
OPEN_IDS = re.compile(r"Q\d+(?:, Q\d+)*")
FINISHED = [  # the lines of a finished reply, in their order
    re.compile(r"Kept: W\d+(?:, W\d+)*"),
    re.compile(r"Q\d+:.*"),
    OPEN,
    re.compile(r"Approved: W\d+|Not approved(?:: changed since shown)?|No approval asked"),
]
KEPT_AT, ANSWER_AT, OPEN_AT, LAST_AT = range(4)
WHERE = ("page", "whiteboard", "chat")
SCHEMA = Path(__file__).resolve().parents[1] / "review.schema.json"


def place(line: str) -> int | None:
    """Give a finished line's place in the order; none when it isn't one."""
    return next((at for at, kind in enumerate(FINISHED) if kind.fullmatch(line)), None)


def is_finished(line: str) -> bool:
    """Tell whether a line is one only a finished reply has."""
    return bool(ANSWER.fullmatch(line)) or place(line) not in {None, ANSWER_AT}


def is_waiting(output: list[str]) -> bool:
    """Tell whether the reply shows something, and waits."""
    return any(line.startswith("Page:") for line in output)


def form(output: list[str], asks: list[str], inputs: dict[str, str]) -> Broken:
    """Find what is wrong with which of the four replies this is, and with one that shows and waits."""
    waiting, finished = is_waiting(output), any(is_finished(line) for line in output)
    missing = [line for line in asks if line.startswith("Missing:")]
    one = waiting != finished and not (finished and asks) if output else asks and len(missing) in {0, len(asks)}
    found: Broken = [] if one else [("reply-form", "reply")]
    if waiting and not finished:
        shown = len(inputs.get("page", "").split()) + ("questions" in inputs)
        pages = [line for line in output if PAGE.fullmatch(line)]
        if pages != output or asks != [WAIT] or shown not in {0, len(pages)}:  # a hook gives no inputs
            found.append(("waiting-reply", "reply"))
    return found


def lines(output: list[str]) -> Broken:
    """Find what is wrong with the finished lines: their order, their answers and their `Open:`."""
    found: Broken = []
    places = [at for line in output if (at := place(line)) is not None]
    once = all(places.count(at) <= 1 for at in (KEPT_AT, OPEN_AT)) and places.count(LAST_AT) == 1
    if len(places) != len(output) or places != sorted(places) or not once:
        found.append(("finished-lines", "reply"))
    answers = [line for line in output if place(line) == ANSWER_AT]
    answered = {line.partition(":")[0] for line in answers}
    if not all(ANSWER.fullmatch(line) for line in answers) or len(answered) != len(answers):
        found.append(("answer-lines", "reply"))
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
    """Find what is wrong with the list of what the owner said, when there is one, and the ids the reply names."""
    found: Broken = []
    path, held = newest(words, step), entries_in(words) or []
    entries = entries_in(path) if path else []
    if any(entry.get("where") not in WHERE for entry in entries or []):
        found.append(("entry-where", path))
    alike = [{key: value for key, value in each.items() if key not in {"id", "at"}} for each in held]
    if entries is None or any(entry not in alike or entry.get("step") != step for entry in entries):
        found.append(("entries-kept", path))
    named = [name for line in output if line.startswith(("Kept:", "Approved:")) for name in re.findall(r"W\d+", line)]
    if not {*named} <= {each.get("id") for each in held}:
        found.append(("ids-in-words", "reply"))
    if any(is_finished(line) for line in output) and not named_kept(output, held, entries or [], step):
        found.append(("kept-named", "Kept"))
    return found


def named_kept(output: list[str], held: list[dict[str, str]], entries: list[dict[str, str]], step: str) -> bool:
    """Tell whether `Kept:` names each entry of the list kept this time, and no approval."""
    names = {name for line in output if line.startswith("Kept:") for name in re.findall(r"W\d+", line)}
    approvals = {each.get("id") for each in held if each.get("kind") == "approval" and each.get("step") == step}
    ids = [
        {kept.get("id") for kept in held if {k: v for k, v in kept.items() if k not in {"id", "at"}} == entry}
        for entry in entries
    ]  # an entry words.json lacks is `entries-kept`'s, so it has no ids here
    return all(names & found for found in ids if found) and not names & approvals


def answers(output: list[str], words: Path, step: str, questions: Path) -> Broken:
    """Find a question whose answer, or whose silence, the reply doesn't give as it is in words.json."""
    asked = read(questions)
    if not isinstance(asked, dict) or "questions" not in asked:
        return [("answers-kept", questions)]
    said = {
        each.get("about"): each.get("words", "")
        for each in entries_in(words) or []
        if each.get("kind") == "answer" and each.get("step") == step
    }
    last = {each["id"]: said.get(f"{each['question']} Pick: {each['pick']}") for each in asked["questions"]}
    silent = [number for number, answer in last.items() if answer is None]
    opened = next((match[1].split(", ") for line in output if (match := OPEN.fullmatch(line))), [])
    given = dict(line.split(": ", 1) for line in output if ANSWER.fullmatch(line))
    # on one line, with what the owner said instead after it or not
    right = all(
        f"{' '.join(text.split())}: ".startswith(f"{' '.join((last.get(number) or ':').split())}: ")
        for number, text in given.items()
    )
    every = sorted([*opened, *given]) == sorted(last)
    return [] if right and every and sorted(opened) == sorted(silent) else [("answers-kept", "reply")]


def shown_in(pages: Any, step: str) -> list[dict[str, str]]:  # ruff: ignore[any-type]: whatever JSON the file holds
    """List each time something of the step was shown, from a pages.json of the right form."""
    return [each for page in pages.get(step, {"pages": {}})["pages"].values() for each in page["shown"]]


def showings(output: list[str], words: Path, step: str, *, finished: bool) -> Broken:
    """Find what is wrong with pages.json, and an approval of a version it doesn't say was shown."""
    pages = read(words.parent / "pages.json")
    try:
        jsonschema.validate(pages, read(SCHEMA))
    except jsonschema.ValidationError:
        return [("pages-form", "pages.json")]
    if not finished:
        return []
    shown, done = shown_in(pages, step), pages.get(step, {}).get("done")
    late = done and all(datetime.fromisoformat(done) >= datetime.fromisoformat(each["at"]) for each in shown)
    found: Broken = [] if late else [("done-kept", "pages.json")]
    versions = {each.get("version") for each in entries_in(words) or [] if output[-1] == f"Approved: {each.get('id')}"}
    return found if versions <= {each["approve"] for each in shown} else [*found, ("approval-shown", output[-1])]


def approval(last: str, words: Path, step: str, approve: str | None) -> Broken:
    """Find what is wrong with the last line: whether an approval was asked, and stands."""
    found: Broken = [("approval-line", last)] if (last == "No approval asked") != (approve is None) else []
    if approve is None:
        return found
    command = shutil.which("words")
    if command is None:
        return [*found, ("words-there", "words")]
    run = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]: PATH's `words`
        [command, "approved", str(words), "--step", step, *approve.split()], capture_output=True, text=True, check=False
    )
    now = run.stdout.strip()
    if last != now and (last.startswith("Approved: ") or now.startswith("Approved: ")):
        found.append(("approval-stands", last))
    return found


def paged(output: list[str]) -> Broken:
    """Find a `Page:` that is a path to a file that isn't there or can't be read."""
    found: Broken = []
    for line in output:
        where = line.removeprefix("Page: ")
        if line.startswith("Page: ") and not LINK.fullmatch(where):
            try:
                Path(where).read_bytes()
            except OSError:
                found.append(("page-there", where))
    return found


def broken(output: list[str], asks: list[str], inputs: dict[str, str]) -> Broken:
    """Find each rule the reply breaks: its id, and where."""
    said = [line for line in asks if ANSWER.fullmatch(line)]  # an answer whose notes hold ` Pick: ` is no question
    asks = [line for line in asks if line not in said]
    after = next((at for at, line in enumerate(output) if place(line) in {OPEN_AT, LAST_AT}), len(output))
    output = [*output[:after], *said, *output[after:]]
    finished = any(is_finished(line) for line in output)
    asking = not output and not any(line.startswith("Missing:") for line in asks)
    found = form(output, asks, inputs) + (lines(output) if finished else [])
    if inputs:
        found += paged(output)
    if "words" not in inputs or "step" not in inputs:
        return found
    words, step = Path(inputs["words"]), inputs["step"]
    if (words.parent / "open-review.json").exists():
        found.append(("no-open-file", "open-review.json"))
    if finished or asking:
        found += kept(output, words, step)
    if finished and "questions" in inputs:
        found += answers(output, words, step, Path(inputs["questions"]))
    if finished or is_waiting(output):
        found += showings(output, words, step, finished=finished)
    if finished:
        found += approval(output[-1], words, step, inputs.get("approve"))
    return found


if __name__ == "__main__":
    sys.exit(skill_check.main(__file__, broken))
