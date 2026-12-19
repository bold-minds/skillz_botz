#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["skill-check @ git+https://github.com/bold-minds/skillz_botz@c4614bf940529e6230162685aae49189b918caa1#subdirectory=skill_check"]
# ///
"""Check settle-question's result against the skill's `## Out` section."""

import re
import sys
from pathlib import Path

import skill_check

KEYS = ("Result", "Question", "Answer", "Source", "Pick", "Why", "Lacks", "Would answer", "New question")
LINE = re.compile(rf"({'|'.join(KEYS)}):(?: (.*))?")
ONCE = KEYS[:-2]  # every key but `Would answer` and `New question`
OWN = {  # the lines each result must have
    "settled": ("Answer", "Source"),
    "default": ("Answer", "Why"),
    "question": ("Pick", "Why"),
    "returned": ("Lacks",),
}
# the lines a result may also have: an MCP that isn't installed is suggested only when nothing settled the question
MAY = {"default": ("Would answer",), "question": ("Would answer",)}
FILE_SOURCE = re.compile(r'(?:"(?P<quote>.+)"(?: \([^()]+\))? in )?(?P<path>/.+):(?P<line>\d+)')
TOOL_SOURCE = re.compile(r"tool: \S.*")
CODE = re.compile(r"`[^`]*`")  # in a pick, a pattern in backticks doesn't count as a blank
BLANK = re.compile(r"<[^<>\s][^<>]*>|_{3,}|\bTBD\b")
NEW_QUESTION = re.compile(r".+; blocks: \S.*")
WOULD_ANSWER = re.compile(r"[^;]*\S[^;]*; \S.*")

type Broken = list[tuple[str, object]]
type Parsed = list[tuple[str, str]]


def words(text: str) -> str:
    """Return the text with each run of whitespace collapsed to one space."""
    return " ".join(text.split())


def asked(output: list[str], asks: list[str]) -> Broken:
    """Find a line this skill never replies with: `Q<n>:`, `Missing:` for another input, or `Missing:` with a result."""
    lines = [line for line in asks if not line.startswith("Missing: question:")]
    lines += asks if output else []
    lines += [line for line in output if line.startswith("Missing:")]
    return [("lacks-not-missing", lines[0])] if lines else []


def shape(output: list[str], parsed: Parsed) -> Broken:
    """Check the lines as a whole: their keys, their order and their values."""
    found: Broken = []
    keys = [key for key, _ in parsed]
    result = next((text for key, text in parsed if key == "Result"), "")
    order = [KEYS.index(key) for key in keys]
    if keys[:2] != ["Result", "Question"] or not output[0].startswith("Result:"):
        found.append(("result-first", "reply"))
    if len(parsed) < len(output) or order != sorted(order):
        found.append(("lines-in-order", "reply"))
    if result not in OWN:
        found.append(("result-value", result or "reply"))
    empty = [key for key, text in parsed if not text]
    if empty:
        found.append(("line-has-value", empty[0]))
    twice = [key for key in ONCE if keys.count(key) > 1]
    if twice:
        found.append(("line-once", twice[0]))
    return found


def own_lines(parsed: Parsed) -> Broken:
    """Find the lines a result is missing, and any lines it has that belong to a different result."""
    keys = {key for key, _ in parsed}
    result = next((text for key, text in parsed if key == "Result"), "")
    if result not in OWN:
        return []
    lacking = [("result-lines", f"{result} lacks {key}") for key in OWN[result] if key not in keys]
    allowed = OWN[result] + MAY.get(result, ())
    foreign = [("own-lines", key) for key in KEYS[2:-1] if key in keys and key not in allowed]
    return lacking + foreign


def quote_found(path: str, number: int, quote: str | None) -> bool:
    """Return whether a file can be read, has the line, and contains the quote on it."""
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError, UnicodeDecodeError:
        return False
    return 0 < number <= len(lines) and (quote is None or quote in lines[number - 1])


def source(value: str) -> Broken:
    """Check a `Source:` value: its form, then the file it points to."""
    found = FILE_SOURCE.fullmatch(value)
    if found:
        path, number, quote = found["path"], int(found["line"]), found["quote"]
        return [] if quote_found(path, number, quote) else [("source-quote-found", path)]
    return [] if TOOL_SOURCE.fullmatch(value) else [("source-form", value)]


def values(parsed: Parsed, inputs: dict[str, str]) -> Broken:
    """Check the values of the lines that have a form of their own."""
    found: Broken = []
    for key, text in parsed:
        if key == "Question" and "question" in inputs and words(text) != words(inputs["question"]):
            found.append(("question-as-given", "Question"))
        if key == "Source" and text:
            found.extend(source(text))
        if key == "Pick" and BLANK.search(CODE.sub("", text)):
            found.append(("pick-complete", text))
        if key == "Would answer" and text and not WOULD_ANSWER.fullmatch(text):
            found.append(("would-answer-form", text))
        if key == "New question" and text and not NEW_QUESTION.fullmatch(text):
            found.append(("new-question-form", text))
    return found


def broken(output: list[str], asks: list[str], inputs: dict[str, str]) -> Broken:
    """Find every rule the reply breaks, with the rule's id and where it breaks."""
    found = asked(output, asks)
    if not output:
        return found if asks else [("result-first", "reply")]
    parsed = [(match[1], (match[2] or "").strip()) for line in output if (match := LINE.fullmatch(line))]
    return [*found, *shape(output, parsed), *own_lines(parsed), *values(parsed, inputs)]


if __name__ == "__main__":
    sys.exit(skill_check.main(__file__, broken))
