#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["skill-check @ git+https://github.com/bold-minds/skillz_botz@fd8eb7eb60f6a263e39c7fb449512266c0c15de9#subdirectory=skill_check"]
# ///
"""Check a settled question's result, as the skill's `## Out` says it."""

import re
import sys
from pathlib import Path

import skill_check

KEYS = ["Result", "Question", "Answer", "Source", "Pick", "Why", "Missing", "New question"]
RESULTS = ["settled", "default", "question", "returned"]
NEEDS = {
    "settled": ["Answer", "Source"],
    "default": ["Answer", "Why"],
    "question": ["Pick", "Why"],
    "returned": ["Missing"],
}
FITS = {
    "Answer": ["settled", "default"],
    "Source": ["settled"],
    "Pick": ["question"],
    "Why": ["default", "question"],
    "Missing": ["returned"],
}
KEY = "|".join(KEYS)
RESULT_LINE = re.compile(rf"({KEY}):(?: (.*))?")
LABELED = re.compile(r"[A-Za-z][A-Za-z ]{0,20}:")
NEW_QUESTION = re.compile(r".*\S; blocks: \S.*")
QUOTED = re.compile(r'"(.+)" in (.+):(\d+)')
SOURCE = [QUOTED, re.compile(r".+:\d+"), re.compile(r"tool: \S.*")]


def parse(lines: list[str]) -> list[tuple[str, str] | None]:
    """Read each line as a key and its value, None when it isn't a result line."""
    parsed = []
    for line in lines:
        found = RESULT_LINE.fullmatch(line)
        parsed.append((found.group(1), found.group(2) or "") if found else None)
    return parsed


def candidates(name: str, inputs: dict[str, str]) -> list[Path]:
    """List the places a quoted file may be: as named, in each work folder, or the words file."""
    places = [Path(name)]
    for work in inputs.get("work", "").split():
        places += [Path(work) / name, Path(work)] if Path(work).is_dir() else [Path(work)]
    if "words" in inputs:
        places.append(Path(inputs["words"]))
    return [place for place in places if place.is_file() and (place.name == Path(name).name)]


def quoted(quote: str, name: str, number: int, inputs: dict[str, str]) -> bool:
    """Tell whether the quote is on that line of that file."""
    for place in candidates(name, inputs):
        try:
            lines = place.read_text(encoding="utf-8").splitlines()
        except OSError, UnicodeDecodeError:
            continue
        if 0 < number <= len(lines) and quote in lines[number - 1]:
            return True
    return False


Found = list[tuple[str, object]]
Pairs = list[tuple[int, tuple[str, str]]]
QUESTION_AT = 2


def line_problems(lines: list[str], parsed: list[tuple[str, str] | None]) -> Found:
    """Find each line that isn't a result line, or has no value."""
    found: Found = []
    for number, (line, pair) in enumerate(zip(lines, parsed, strict=True), 1):
        if pair is None and LABELED.match(line):
            found.append(("line-form", number))
        elif pair is None:
            found.append(("no-stray-lines", number))
        elif not pair[1]:
            found.append(("no-empty-value", number))
    return found


def order_problems(parsed: list[tuple[str, str] | None], pairs: Pairs) -> Found:
    """Find a reply whose lines are out of order, or whose `Question:` isn't second."""
    found: Found = []
    order = [KEYS.index(key) for _, (key, _) in pairs]
    if parsed[0] is None or parsed[0][0] != "Result" or order != sorted(order):
        found.append(("lines-in-order", 1))
    if len(parsed) < QUESTION_AT or parsed[1] is None or parsed[1][0] != "Question":
        found.append(("question-second", QUESTION_AT))
    return found


def result_problems(result: str, pairs: Pairs) -> Found:
    """Find the lines a result lacks, and those that don't fit it."""
    keys = [key for _, (key, _) in pairs if key != "New question"]
    found: Found = [("once-each", key) for key in dict.fromkeys(keys) if keys.count(key) > 1]
    if result in RESULTS:
        found += [("result-lines-needed", f"{result} lacks {key}") for key in NEEDS[result] if key not in keys]
        found += [("lines-fit-result", number) for number, (key, _) in pairs if key in FITS and result not in FITS[key]]
    return found


def value_problems(pairs: Pairs, inputs: dict[str, str]) -> Found:
    """Find each value that isn't in its form, or isn't as given."""
    found: Found = []
    for number, (key, value) in pairs:
        if value and key == "New question" and not NEW_QUESTION.fullmatch(value):
            found.append(("new-question-form", number))
        if value and key == "Source" and not any(form.fullmatch(value) for form in SOURCE):
            found.append(("source-form", number))
        if key == "Question" and "question" in inputs and value.split() != inputs["question"].split():
            found.append(("question-as-given", number))
        quote = QUOTED.fullmatch(value) if key == "Source" else None
        has_files = "work" in inputs or "words" in inputs
        if quote and has_files and not quoted(quote.group(1), quote.group(2), int(quote.group(3)), inputs):
            found.append(("quote-in-file", number))
    return found


def broken(output: list[str], asks: list[str], inputs: dict[str, str]) -> Found:
    """Find each rule the reply breaks: its id, and where."""
    if not output:
        return [] if asks else [("reply-exists", "the reply")]
    lines = list(output)
    missing = [ask for ask in asks if ask.startswith("Missing:")]
    if missing:  # `Missing:` comes before the `New question:` lines
        at = next((i for i, line in enumerate(lines) if line.startswith("New question:")), len(lines))
        lines[at:at] = missing
    parsed = parse(lines)
    found = line_problems(lines, parsed)
    pairs = [(number, pair) for number, pair in enumerate(parsed, 1) if pair]
    results = [(number, value) for number, (key, value) in pairs if key == "Result"]
    if not results:
        return [*found, ("reply-has-result", "the reply")]
    found += [("result-value", number) for number, value in results if value not in RESULTS]
    found += order_problems(parsed, pairs)
    found += result_problems(results[0][1], pairs)
    return found + value_problems(pairs, inputs)


if __name__ == "__main__":
    sys.exit(skill_check.main(__file__, broken))
