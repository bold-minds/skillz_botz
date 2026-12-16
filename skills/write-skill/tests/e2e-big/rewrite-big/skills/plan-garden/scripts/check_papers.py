# Copyright 2026 Bold Minds
"""Check the three papers made from a garden plan: the seed order, the calendar and the page.

Usage:
    check_papers.py <folder>

The folder holds garden.json, plan.json, order.csv, calendar.csv and plan.md. Run check_plan.py first: this script
takes plan.json as right and only asks whether the papers agree with it.

Prints OK, or a line for each thing wrong, after the name of the paper it is in. Exits 0, 1, or 2 when a file is
missing or can't be read.
"""

import argparse
import csv
import io
import itertools
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, NamedTuple

ORDER_COLUMNS = ["crop", "variety", "packets", "seeds", "why"]
CALENDAR_COLUMNS = ["week", "bed", "crop", "job", "minutes"]
WEEKS = 52
BOX_YEARS = 3  # how long seed in the box is counted on
SPARE = 4 / 3  # seeds for each plant wanted
STEP = 5  # minutes are given in fives
LONGEST_JOB = 120  # minutes
MAX_JOBS = 7  # in any one week of the calendar, however short they are
VERBS = (
    "Sow",
    "Plant",
    "Pick",
    "Water",
    "Weed",
    "Thin",
    "Tie",
    "Feed",
    "Cover",
    "Harden",
    "Dig",
    "Lift",
    "Clear",
    "Mulch",
    "Check",
)

GLANCE, LEFT_OUT, WRONG = "At a glance", "What was left out", "What could go wrong"
PAGE_WORDS = 900
TABLE_COLUMNS = 4
FEWEST_RISKS, MOST_RISKS = 3, 5
PUFF = ("simply", "obviously", "hopefully", "bountiful", "lush", "journey", "green thumb", "bursting")

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
BULLET = re.compile(r"^\s*(?:[-*]|\d+\.)\s+")
TABLE_RULE = re.compile(r"^\|?[\s:|-]+\|?$")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")

type Record = dict[str, Any]
type Rows = list[dict[str, str]]


class Stop(Exception):  # ruff: ignore[exception-class-without-error-suffix]
    """A file that can't be checked, with the line that says so."""


class Section(NamedTuple):
    """A `##` section of the page: its heading's words, and the lines under it."""

    title: str
    lines: list[str]


class Papers(NamedTuple):
    """Everything in the folder, read once."""

    garden: Record
    plan: Record
    order: Rows
    calendar: Rows
    page: str


# --- reading ---------------------------------------------------------------------------------------------------------


def text(path: Path) -> str:
    """Read a file's text.

    Raises:
        Stop: It is missing, or isn't UTF-8.

    """
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        message = f"can't read {path}: {error.strerror}"
        raise Stop(message) from error
    except UnicodeDecodeError as error:
        message = f"{path} isn't UTF-8 text"
        raise Stop(message) from error


def record(path: Path) -> Record:
    """Read a JSON file that holds one object.

    Raises:
        Stop: It isn't JSON, or holds something else.

    """
    try:
        found = json.loads(text(path))
    except ValueError as error:
        message = f"{path} isn't JSON: {error}"
        raise Stop(message) from error
    if not isinstance(found, dict):
        message = f"{path} must hold one object"
        raise Stop(message)
    return found


def table(path: Path, columns: list[str]) -> Rows:
    """Read a CSV file whose first line must be exactly these columns.

    Raises:
        Stop: The first line is another one, or a line has too many or too few fields.

    """
    reader = csv.DictReader(io.StringIO(text(path)))
    if reader.fieldnames != columns:
        message = f"{path.name} must start with the line {','.join(columns)}"
        raise Stop(message)
    rows = list(reader)
    for number, row in enumerate(rows, 2):
        if None in row or None in row.values():
            message = f"{path.name} line {number} doesn't have {len(columns)} fields; quote a field with a comma in it"
            raise Stop(message)
    return rows


def read(folder: Path) -> Papers:
    """Read the five files of a plan."""
    return Papers(
        garden=record(folder / "garden.json"),
        plan=record(folder / "plan.json"),
        order=table(folder / "order.csv", ORDER_COLUMNS),
        calendar=table(folder / "calendar.csv", CALENDAR_COLUMNS),
        page=text(folder / "plan.md"),
    )


# --- small helpers ---------------------------------------------------------------------------------------------------


def whole(value: str) -> int | None:
    """Turn a field into a whole number; None when it isn't one."""
    return int(value) if re.fullmatch(r"\d+", value.strip()) else None


def key(crop: str, variety: str) -> tuple[str, str]:
    """Make a crop and its variety comparable between two files."""
    return crop.strip().lower(), variety.strip().lower()


def from_seed(plan: Record) -> dict[tuple[str, str], int]:
    """Count the plants wanted from seed, by crop and variety."""
    wanted: Counter[tuple[str, str]] = Counter()
    for planting in plan["plantings"]:
        if planting["how"] != "bought":
            wanted[key(planting["crop"], planting["variety"])] += planting["plants"]
    return wanted


def weeks_of(calendar: Rows) -> dict[int, Rows]:
    """Group the calendar's lines by week, leaving out lines whose week isn't a number."""
    groups: dict[int, Rows] = defaultdict(list)
    for row in calendar:
        week = whole(row["week"])
        if week is not None:
            groups[week].append(row)
    return groups


def sections(page: str) -> list[Section]:
    """Cut the page at its `##` headings; what stands before the first is left out."""
    found: list[Section] = []
    for line in page.splitlines():
        heading = HEADING.match(line)
        if heading and heading[1] == "##":
            found.append(Section(heading[2], []))
        elif found:
            found[-1].lines.append(line)
    return found


def prose(page: str) -> list[str]:
    """List the page's paragraphs and bullets, without headings and tables, each on one line."""
    blocks: list[str] = []
    fresh = True
    for line in page.splitlines():
        if not line.strip() or HEADING.match(line) or line.lstrip().startswith("|"):
            fresh = True
            continue
        if fresh or BULLET.match(line):
            blocks.append(BULLET.sub("", line).strip())
        else:
            blocks[-1] += f" {line.strip()}"
        fresh = False
    return blocks


def metres(centimetres: int) -> str:
    """Write a length in metres the short way: 3, 1.2, 0.75."""
    return f"{centimetres / 100:g}"


def mentions(words: str, name: str) -> bool:
    """Tell whether a text names a crop, plural or not."""
    return re.search(rf"\b{re.escape(name)}(?:e?s)?\b", words, re.IGNORECASE) is not None


# --- the order -------------------------------------------------------------------------------------------------------


def order_lines(papers: Papers) -> list[str]:
    """Check each line of the order by itself, and against what the plan sows."""
    found = []
    wanted = from_seed(papers.plan)
    seen: set[tuple[str, str]] = set()
    for number, row in enumerate(papers.order, 2):
        line, name = f"line {number}", key(row["crop"], row["variety"])
        packets, seeds = whole(row["packets"]), whole(row["seeds"])
        if name in seen:
            found.append(f"{line}: {row['crop']} {row['variety']} is on the order twice")
        seen.add(name)
        if name not in wanted:
            found.append(f"{line}: the plan sows no {row['crop']} {row['variety']}")
            continue
        if not packets:
            found.append(f"{line}: packets must be a whole number, 1 or more, not {row['packets']!r}")
        needed = wanted[name] * SPARE
        if seeds is None:
            found.append(f"{line}: seeds must be a whole number, not {row['seeds']!r}")
        elif seeds < needed:
            found.append(f"{line}: {seeds} seeds for {wanted[name]} plants; a third more than the plants is needed")
        if not row["why"].strip():
            found.append(f"{line}: say what it is for")
    return found


def order_whole(papers: Papers) -> list[str]:
    """Check that everything sown comes from the order or from seed in the box that is still good."""
    ordered = {row["crop"].strip().lower() for row in papers.order}
    box = {entry["crop"] for entry in papers.garden.get("box", []) if entry.get("age", BOX_YEARS) < BOX_YEARS}
    sown = {crop for crop, _ in from_seed(papers.plan)}
    return [f"{crop} is sown, but is neither ordered nor in the box" for crop in sorted(sown - ordered - box)]


def order_amounts(papers: Papers) -> list[str]:
    """Add up the packets of each crop, all its varieties together."""
    most = 3
    packets: Counter[str] = Counter()
    for row in papers.order:
        packets[row["crop"].strip().lower()] += whole(row["packets"]) or 0
    return [f"{count} packets of {crop}; order {most} at most" for crop, count in packets.items() if count > most]


# --- the calendar ----------------------------------------------------------------------------------------------------


def calendar_lines(papers: Papers) -> list[str]:
    """Check each line of the calendar by itself: its week, bed, job and minutes."""
    found = []
    beds = {bed["name"] for bed in papers.garden["beds"]}
    for number, row in enumerate(papers.calendar, 2):
        line = f"line {number}"
        week, minutes = whole(row["week"]), whole(row["minutes"])
        if week is None or not 1 <= week <= WEEKS:
            found.append(f"{line}: week must be a number from 1 to {WEEKS}, not {row['week']!r}")
        if row["bed"] and row["bed"] not in beds:
            found.append(f"{line}: there is no bed {row['bed']!r}")
        if row["job"].split(" ")[0] not in VERBS:
            found.append(f"{line}: {row['job']!r} must start with one of {', '.join(VERBS)}")
        if not minutes or minutes % STEP:
            found.append(f"{line}: minutes must be in steps of {STEP}, not {row['minutes']!r}")
        elif minutes > LONGEST_JOB:
            found.append(f"{line}: {minutes} minutes is too long for one job; split it over two weeks")
    numbers = [week for row in papers.calendar if (week := whole(row["week"])) is not None]
    if numbers != sorted(numbers):
        found.append("the weeks aren't in order")
    return found


def calendar_load(papers: Papers) -> list[str]:
    """Check that no week asks for more than the gardener has to give."""
    found = []
    most = papers.garden["hours"] * 60
    for week, rows in sorted(weeks_of(papers.calendar).items()):
        minutes = sum(whole(row["minutes"]) or 0 for row in rows)
        if minutes > most:
            found.append(f"week {week} takes {minutes} minutes; there are {most}")
        if len(rows) > MAX_JOBS:
            found.append(f"week {week} has {len(rows)} jobs; move {len(rows) - MAX_JOBS} to another week")
    return found


def calendar_order(papers: Papers) -> list[str]:
    """Check the order of the jobs inside each week."""
    found = []
    for week, rows in sorted(weeks_of(papers.calendar).items()):
        minutes = [whole(row["minutes"]) or 0 for row in rows]
        if any(after > before for before, after in itertools.pairwise(minutes)):
            found.append(f"week {week}: put the longest job first, and the rest after it down to the shortest")
    return found


def calendar_plantings(papers: Papers) -> list[str]:
    """Check that each planting is sown, planted out and first picked in the week the plan says."""
    jobs = {
        (whole(row["week"]), row["bed"], row["crop"].strip().lower(), row["job"].split(" ")[0])
        for row in papers.calendar
    }
    found = []
    for planting in papers.plan["plantings"]:
        needed = [("Pick", planting["from"])]
        if planting["how"] != "bought":
            needed.append(("Sow", planting["sow"]))
        if planting["how"] != "direct":
            needed.append(("Plant", planting["out"]))
        found += [
            f"week {week} has no {verb!r} job for {planting['crop']} in bed {planting['bed']}"
            for verb, week in needed
            if (week, planting["bed"], planting["crop"], verb) not in jobs
        ]
    return found


# --- the page --------------------------------------------------------------------------------------------------------


def page_sections(papers: Papers) -> list[str]:
    """Check that the page has a title, then the glance, the beds in the garden's order, and the two closing parts."""
    found = []
    if not papers.page.startswith("# "):
        found.append("it must start with a '# ' title")
    titles = [section.title for section in sections(papers.page)]
    names = [bed["name"] for bed in papers.garden["beds"]]
    wanted = [GLANCE, *(f"Bed {name}" for name in names), LEFT_OUT, WRONG]
    if len(titles) != len(wanted):
        found.append(f"it has {len(titles)} sections; it needs {len(wanted)}: {', '.join(wanted)}")
        return found
    for title, want in zip(titles, wanted, strict=True):
        if title != want and not title.startswith(f"{want} "):
            found.append(f"section {title!r} is where {want!r} goes")
    return found


def bed_headings(papers: Papers) -> list[str]:
    """Check what stands after the bed's name in its heading."""
    titles = [section.title for section in sections(papers.page) if section.title.startswith("Bed ")]
    found = []
    for bed in papers.garden["beds"]:
        want = f"Bed {bed['name']} ({metres(bed['length'])} x {metres(bed['width'])} m)"
        if want not in titles:
            found.append(f"head the section of bed {bed['name']} with its size: '## {want}'")
    return found


def page_crops(papers: Papers) -> list[str]:
    """Check that each bed's section names what is planted in it, and that each crop left out is explained."""
    found = []
    parts = {section.title: "\n".join(section.lines) for section in sections(papers.page)}
    for bed in papers.garden["beds"]:
        name = f"Bed {bed['name']}"
        words = next((part for title, part in parts.items() if f"{title} ".startswith(f"{name} ")), "")
        crops = {planting["crop"] for planting in papers.plan["plantings"] if planting["bed"] == bed["name"]}
        found += [
            f"the section of bed {bed['name']} doesn't name {crop}" for crop in sorted(crops - named(words, crops))
        ]
    crops = {entry["crop"] for entry in papers.plan.get("left_out", [])}
    found += [f"'{LEFT_OUT}' doesn't name {crop}" for crop in sorted(crops - named(parts.get(LEFT_OUT, ""), crops))]
    return found


def named(words: str, crops: set[str]) -> set[str]:
    """Pick out the crops a text names."""
    return {crop for crop in crops if mentions(words, crop)}


def page_words(papers: Papers) -> list[str]:
    """Check the page's words: how many in all, the ones never used, and how they are put together."""
    found = []
    count = len(papers.page.split())
    if count > PAGE_WORDS:
        found.append(f"it has {count} words; {PAGE_WORDS} is the most")
    lowered = papers.page.lower()
    found += [f"take out {word!r}" for word in PUFF if re.search(rf"\b{word}\b", lowered)]
    for block in prose(papers.page):
        for sentence in SENTENCE_END.split(block):
            length = len(sentence.split())
            if length > 24:  # ruff: ignore[magic-value-comparison]
                found.append(f"a sentence has {length} words, 24 is the most: '{' '.join(sentence.split()[:6])}...'")
    return found


def page_tables(papers: Papers) -> list[str]:
    """Check that no table is too wide to read on a phone."""
    found = []
    for number, line in enumerate(papers.page.splitlines(), 1):
        if not TABLE_RULE.match(line) or "-" not in line or "|" not in line:
            continue
        columns = len([cell for cell in line.strip().strip("|").split("|") if cell.strip()])
        if columns > TABLE_COLUMNS:
            found.append(f"the table at line {number} has {columns} columns; {TABLE_COLUMNS} is the most")
    return found


def page_risks(papers: Papers) -> list[str]:
    """Check that the closing part lists three to five things that could go wrong."""
    lines = next((section.lines for section in sections(papers.page) if section.title == WRONG), [])
    count = sum(1 for line in lines if BULLET.match(line))
    if FEWEST_RISKS <= count <= MOST_RISKS:
        return []
    return [f"'{WRONG}' lists {count} things; it needs {FEWEST_RISKS} to {MOST_RISKS}"]


CHECKS = {
    "order.csv": (order_lines, order_whole, order_amounts),
    "calendar.csv": (calendar_lines, calendar_load, calendar_order, calendar_plantings),
    "plan.md": (page_sections, bed_headings, page_crops, page_words, page_tables, page_risks),
}


def main(argv: list[str] | None = None) -> int:
    """Check the papers in the folder named on the command line."""
    parser = argparse.ArgumentParser(description="Check the papers made from a garden plan.")
    parser.add_argument("folder", type=Path, help="the folder with the plan and its papers")
    args = parser.parse_args(argv)
    try:
        papers = read(args.folder)
        found = [(name, line) for name, checks in CHECKS.items() for check in checks for line in check(papers)]
    except Stop as stop:
        sys.stdout.write(f"check-papers: {stop}\n")
        return 2
    except (KeyError, TypeError) as error:
        sys.stdout.write(f"check-papers: garden.json or plan.json isn't right ({error!r}); run check_plan.py first\n")
        return 2
    sys.stdout.write("".join(f"- {name}: {line}\n" for name, line in found) or "OK\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
