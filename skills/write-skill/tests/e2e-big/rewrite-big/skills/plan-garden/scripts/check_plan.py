# Copyright 2026 Bold Minds
"""Check a garden plan against the garden it is for.

Usage:
    check_plan.py <garden.json> <plan.json>

Prints OK, or a line for each thing wrong with the plan. Exits 0 when the plan is fine, 1 when it isn't, and 2 when a
file can't be read at all.
"""

import argparse
import itertools
import json
import operator
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, NamedTuple

WEEKS = 52


class Crop(NamedTuple):
    """One line of the table in references/crops.md."""

    family: str
    apart: int  # cm between two plants in a row
    rows: int  # cm between two rows
    how: str  # the ways it may be started, by first letter: direct, indoors, bought
    indoors: int  # weeks under cover before it goes out; 0 when it never is
    out_from: int  # the first week it can be outside, counted from the last frost
    tender: bool
    weeks: int  # from the ground to the first picking


CROPS = {
    "tomato": Crop("nightshade", 50, 70, "ib", 8, 1, tender=True, weeks=10),
    "pepper": Crop("nightshade", 45, 50, "ib", 10, 2, tender=True, weeks=11),
    "aubergine": Crop("nightshade", 60, 60, "ib", 10, 2, tender=True, weeks=12),
    "potato": Crop("nightshade", 35, 65, "d", 0, -3, tender=True, weeks=13),
    "cucumber": Crop("squash", 45, 90, "dib", 4, 2, tender=True, weeks=8),
    "courgette": Crop("squash", 90, 90, "dib", 4, 1, tender=True, weeks=7),
    "winter squash": Crop("squash", 120, 120, "dib", 4, 1, tender=True, weeks=14),
    "sweetcorn": Crop("grass", 35, 45, "di", 4, 1, tender=True, weeks=11),
    "french bean": Crop("pea", 15, 45, "di", 3, 1, tender=True, weeks=8),
    "runner bean": Crop("pea", 20, 60, "di", 3, 1, tender=True, weeks=11),
    "pea": Crop("pea", 7, 60, "d", 0, -6, tender=False, weeks=12),
    "broad bean": Crop("pea", 20, 45, "d", 0, -8, tender=False, weeks=15),
    "cabbage": Crop("cabbage", 45, 45, "dib", 6, -5, tender=False, weeks=14),
    "kale": Crop("cabbage", 45, 50, "dib", 6, -5, tender=False, weeks=9),
    "broccoli": Crop("cabbage", 45, 60, "dib", 6, -4, tender=False, weeks=12),
    "cauliflower": Crop("cabbage", 60, 60, "ib", 6, -3, tender=False, weeks=15),
    "radish": Crop("cabbage", 3, 15, "d", 0, -6, tender=False, weeks=4),
    "turnip": Crop("cabbage", 12, 30, "d", 0, -5, tender=False, weeks=8),
    "carrot": Crop("carrot", 5, 25, "d", 0, -4, tender=False, weeks=12),
    "parsnip": Crop("carrot", 12, 30, "d", 0, -5, tender=False, weeks=24),
    "celeriac": Crop("carrot", 30, 40, "ib", 10, -1, tender=False, weeks=20),
    "parsley": Crop("carrot", 15, 25, "dib", 8, -4, tender=False, weeks=10),
    "onion": Crop("onion", 10, 25, "di", 8, -6, tender=False, weeks=18),
    "leek": Crop("onion", 15, 30, "ib", 10, -4, tender=False, weeks=20),
    "lettuce": Crop("daisy", 25, 30, "dib", 4, -4, tender=False, weeks=7),
    "spinach": Crop("beet", 10, 30, "d", 0, -6, tender=False, weeks=7),
    "chard": Crop("beet", 30, 40, "di", 4, -3, tender=False, weeks=9),
    "beetroot": Crop("beet", 10, 30, "di", 4, -4, tender=False, weeks=11),
    "basil": Crop("mint", 20, 25, "ib", 6, 2, tender=True, weeks=6),
}

WAYS = {"direct": "d", "indoors": "i", "bought": "b"}
EDGE = 10  # cm left free inside a bed's boards
FRUITING = frozenset({"tomato", "pepper", "aubergine", "cucumber", "courgette", "winter squash", "sweetcorn"})
FRUITING_SUN = 6  # hours of direct sun a day
LEAF_SUN = 3
MAX_SHARE = 0.4  # of all the ground there is, for any one crop: a single bad year for it can't empty the kitchen
MAX_GAP = 6  # weeks a bed may stand empty in the season before the plan has to say why
WHY_WORDS = 20
CLIMB = frozenset({"pea", "runner bean", "cucumber"})
QUICK = frozenset({"lettuce", "radish"})  # gone too fast to tire the soil
BAD_PAIRS = (
    (frozenset({"onion", "leek"}), frozenset({"pea", "broad bean", "french bean", "runner bean"})),
    (frozenset({"potato"}), frozenset({"tomato", "winter squash"})),
)

GARDEN_FIELDS = {"last_frost": int, "first_frost": int, "hours": int, "people": int, "beds": list, "wants": list}
BED_FIELDS = {"name": str, "length": int, "width": int, "sun": int, "last": list}
PLANTING_FIELDS = {
    "bed": str,
    "crop": str,
    "variety": str,
    "how": str,
    "out": int,
    "from": int,
    "to": int,
    "plants": int,
    "apart": int,
    "why": str,
}

type Record = dict[str, Any]


class Stop(Exception):  # ruff: ignore[exception-class-without-error-suffix]
    """A file that can't be checked, with the line that says so."""


# --- reading ---------------------------------------------------------------------------------------------------------


def load(path: Path) -> Record:
    """Read a JSON file that holds one object.

    Raises:
        Stop: It can't be read, isn't JSON, or holds something else.

    """
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        message = f"can't read {path}: {error.strerror}"
        raise Stop(message) from error
    except ValueError as error:
        message = f"{path} isn't JSON: {error}"
        raise Stop(message) from error
    if not isinstance(found, dict):
        message = f"{path} holds a {type(found).__name__}, not an object"
        raise Stop(message)
    return found


def misfits(record: Record, fields: dict[str, type], where: str) -> list[str]:
    """Name each field that is missing from a record, or holds the wrong kind of thing."""
    found = []
    for field, kind in fields.items():
        if field not in record:
            found.append(f"{where} has no {field!r}")
        elif not isinstance(record[field], kind) or isinstance(record[field], bool):
            found.append(f"{where}: {field!r} must be {kind.__name__}, not {record[field]!r}")
    return found


# --- small helpers ---------------------------------------------------------------------------------------------------


def label(planting: Record) -> str:
    """Name a planting the way a message does."""
    return f"bed {planting['bed']}, {planting['crop']} (week {planting['out']})"


def ground(planting: Record) -> int:
    """Give the square centimetres a planting covers."""
    return planting["plants"] * planting["apart"] * CROPS[planting["crop"]].rows


def size(bed: Record) -> int:
    """Give a bed's square centimetres, edges and all."""
    return bed["length"] * bed["width"]


def in_ground(planting: Record, week: int) -> bool:
    """Tell whether a planting stands in its bed in a week."""
    return planting["out"] <= week <= planting["to"]


def together(one: Record, other: Record) -> bool:
    """Tell whether two plantings share a bed at some moment."""
    return one["bed"] == other["bed"] and one["out"] <= other["to"] and other["out"] <= one["to"]


def by_bed(plan: Record) -> dict[str, list[Record]]:
    """Group the plantings by bed, each group in the order it goes in."""
    groups: dict[str, list[Record]] = defaultdict(list)
    for planting in sorted(plan["plantings"], key=operator.itemgetter("out")):
        groups[planting["bed"]].append(planting)
    return groups


def runs(weeks: list[int]) -> list[tuple[int, int]]:
    """Join week numbers that follow each other into (first, last) pairs."""
    found: list[tuple[int, int]] = []
    for week in weeks:
        if found and found[-1][1] == week - 1:
            found[-1] = (found[-1][0], week)
        else:
            found.append((week, week))
    return found


# --- the shape of both files -----------------------------------------------------------------------------------------


def shape_garden(garden: Record) -> list[str]:
    """Check that the garden file says everything the plan is held to."""
    found = misfits(garden, GARDEN_FIELDS, "garden")
    if found:
        return found
    for number, bed in enumerate(garden["beds"], 1):
        found += misfits(bed, BED_FIELDS, f"garden bed {number}")
    if not garden["beds"]:
        found.append("garden has no beds")
    if not found and garden["last_frost"] >= garden["first_frost"]:
        found.append("the last frost of spring must come before the first frost of autumn")
    names = Counter(bed.get("name") for bed in garden["beds"])
    found += [f"two beds are named {name!r}" for name, count in names.items() if count > 1]
    return found


def shape_plan(garden: Record, plan: Record) -> list[str]:
    """Check each planting's fields, and that its bed, its crop and its way of starting exist."""
    if not isinstance(plan.get("plantings"), list) or not plan["plantings"]:
        return ["plan has no 'plantings'"]
    found = []
    beds = {bed["name"] for bed in garden["beds"]}
    for number, planting in enumerate(plan["plantings"], 1):
        where = f"planting {number}"
        wrong = misfits(planting, PLANTING_FIELDS, where)
        if wrong:
            found += wrong
            continue
        if planting["bed"] not in beds:
            found.append(f"{where}: there is no bed {planting['bed']!r}")
        if planting["crop"] not in CROPS:
            found.append(f"{where}: {planting['crop']!r} isn't in the crop table")
        if planting["how"] not in WAYS:
            found.append(f"{where}: 'how' must be one of {', '.join(WAYS)}, not {planting['how']!r}")
        if planting["how"] != "bought" and not isinstance(planting.get("sow"), int):
            found.append(f"{where}: it is started from seed, so it needs a 'sow' week")
        found += [
            f"{where}: {field!r} is week {planting[field]}; weeks run from 1 to {WEEKS}"
            for field in ("sow", "out", "from", "to")
            if isinstance(planting.get(field), int) and not 1 <= planting[field] <= WEEKS
        ]
        if planting["plants"] < 1:
            found.append(f"{where}: it has no plants")
    return found + shape_lists(plan)


def shape_lists(plan: Record) -> list[str]:
    """Check that the plan's two other lists, when it has them, are lists."""
    return [f"plan: {key!r} must be a list" for key in ("bare", "left_out") if not isinstance(plan.get(key, []), list)]


# --- what goes where -------------------------------------------------------------------------------------------------


def methods(_garden: Record, plan: Record) -> list[str]:
    """Check that each crop is started in a way it puts up with."""
    found = []
    for planting in plan["plantings"]:
        allowed = [way for way, letter in WAYS.items() if letter in CROPS[planting["crop"]].how]
        if planting["how"] not in allowed:
            found.append(f"{label(planting)}: start it {' or '.join(allowed)}, not {planting['how']}")
    return found


def spacing(_garden: Record, plan: Record) -> list[str]:
    """Check that no planting is set closer than the table allows."""
    return [
        f"{label(planting)}: plants are {planting['apart']} cm apart; "
        f"the table asks for {CROPS[planting['crop']].apart}"
        for planting in plan["plantings"]
        if planting["apart"] < CROPS[planting["crop"]].apart
    ]


def room(garden: Record, plan: Record) -> list[str]:
    """Check, week by week, that what stands in a bed fits inside its edges."""
    found = []
    groups = by_bed(plan)
    for bed in garden["beds"]:
        free = (bed["length"] - 2 * EDGE) * (bed["width"] - 2 * EDGE)
        worst, worst_week = 0, 0
        for week in range(1, WEEKS + 1):
            used = sum(ground(planting) for planting in groups[bed["name"]] if in_ground(planting, week))
            if used > worst:
                worst, worst_week = used, week
        if worst > free:
            over = round(100 * (worst - free) / free)
            found.append(f"bed {bed['name']} is {over}% over full in week {worst_week}")
    return found


def shares(garden: Record, plan: Record) -> list[str]:
    """Compare each crop's ground with the share it may have."""
    whole = sum(size(bed) for bed in garden["beds"])
    used: Counter[str] = Counter()
    for planting in plan["plantings"]:
        used[planting["crop"]] += ground(planting)
    return [
        f"{crop} takes {round(100 * taken / whole)}% of the garden; the most is {round(100 * MAX_SHARE)}%"
        for crop, taken in used.items()
        if taken > MAX_SHARE * whole
    ]


def sun(garden: Record, plan: Record) -> list[str]:
    """Check that fruiting crops are in the sun, and that no bed in deep shade is planted."""
    hours = {bed["name"]: bed["sun"] for bed in garden["beds"]}
    found = []
    for planting in plan["plantings"]:
        needed = FRUITING_SUN if planting["crop"] in FRUITING else LEAF_SUN
        if hours[planting["bed"]] < needed:
            found.append(f"{label(planting)}: needs {needed} hours of sun, the bed gets {hours[planting['bed']]}")
    return found


def climbers(_garden: Record, plan: Record) -> list[str]:
    """Count the beds that need something to climb."""
    frames = 2
    beds = sorted({planting["bed"] for planting in plan["plantings"] if planting["crop"] in CLIMB})
    if len(beds) > frames:
        return [f"climbing crops are in {len(beds)} beds ({', '.join(beds)}); keep them to {frames}"]
    return []


def neighbours(_garden: Record, plan: Record) -> list[str]:
    """Check that no two crops that harm each other share a bed."""
    found = []
    for one, other in itertools.combinations(plan["plantings"], 2):
        if not together(one, other):
            continue
        pair = {one["crop"], other["crop"]}
        for left, right in BAD_PAIRS:
            if pair & left and pair & right:
                found.append(f"{label(one)}: keep it away from {other['crop']}")
    return found


# --- families --------------------------------------------------------------------------------------------------------


def rotation(garden: Record, plan: Record) -> list[str]:
    """Check each bed's families against last year's, and against what stood there earlier this year."""
    found = []
    before = {bed["name"]: set(bed["last"]) for bed in garden["beds"]}
    for bed, plantings in by_bed(plan).items():
        for planting in plantings:
            family = CROPS[planting["crop"]].family
            if family in before[bed]:
                found.append(f"{label(planting)}: the {family} family was in this bed last year")
        for earlier, later in itertools.combinations(plantings, 2):
            same = CROPS[earlier["crop"]].family == CROPS[later["crop"]].family
            if same and later["out"] > earlier["to"] and later["crop"] not in QUICK:
                found.append(f"{label(later)}: it follows {earlier['crop']}, which is the same family")
    return found


# --- weeks -----------------------------------------------------------------------------------------------------------


def sowing(_garden: Record, plan: Record) -> list[str]:
    """Check the week each planting is sown against the week it goes out."""
    found = []
    for planting in plan["plantings"]:
        name, out, weeks = label(planting), planting["out"], CROPS[planting["crop"]].indoors
        if planting["how"] == "direct" and planting["sow"] != out:
            found.append(f"{name}: sown straight in the bed, so 'sow' and 'out' are the same week")
        if planting["how"] == "indoors":
            lead = out - planting["sow"]
            if abs(lead - weeks) > 1:
                found.append(f"{name}: {lead} weeks indoors; the table says {weeks}, give or take one")
            if planting["sow"] < 5:  # ruff: ignore[magic-value-comparison]
                found.append(f"{name}: sown indoors in week {planting['sow']}; week 5 is the earliest")
        if planting["how"] == "bought" and "sow" in planting:
            found.append(f"{name}: bought as a plant, so it has no 'sow' week")
    return found


def timing(garden: Record, plan: Record) -> list[str]:
    """Check the weeks in the ground and of picking against the frosts, the table and each other."""
    found = []
    for planting in plan["plantings"]:
        crop, name = CROPS[planting["crop"]], label(planting)
        out, first, last = planting["out"], planting["from"], planting["to"]
        earliest = garden["last_frost"] + crop.out_from
        if out < earliest:
            found.append(f"{name}: week {earliest} is the first it can be outside")
        if first < out + crop.weeks:
            found.append(f"{name}: picked from week {first}; it isn't ready before week {out + crop.weeks}")
        if last < first:
            found.append(f"{name}: the last picking, week {last}, is before the first, week {first}")
        if crop.tender and last > garden["first_frost"]:
            found.append(f"{name}: frost kills it in week {garden['first_frost']}, but it is picked to week {last}")
    return found


def listed(_garden: Record, plan: Record) -> list[str]:
    """Walk the plan's list from top to bottom."""
    found = []
    for above, below in itertools.pairwise(plan["plantings"]):
        if below["out"] < above["out"]:
            found.append(f"{label(below)} is listed after {label(above)}; list plantings by the week they go out")
    return found


def gaps(garden: Record, plan: Record) -> list[str]:
    """Check that a bed left empty for long in the season is in `bare`, with a reason."""
    found = []
    groups = by_bed(plan)
    said = {(entry.get("bed"), week) for entry in plan.get("bare", []) if entry.get("why") for week in spanned(entry)}
    for bed in garden["beds"]:
        empty = [
            week
            for week in range(garden["last_frost"], garden["first_frost"] + 1)
            if not any(in_ground(planting, week) for planting in groups[bed["name"]])
        ]
        for start, end in runs(empty):
            if end - start + 1 > MAX_GAP and not all((bed["name"], week) in said for week in range(start, end + 1)):
                found.append(f"bed {bed['name']} is empty from week {start} to {end}; plant it, or say why in 'bare'")
    return found


def spanned(entry: Record) -> range:
    """Give the weeks an entry of `bare` covers; none when it doesn't say."""
    start, end = entry.get("from"), entry.get("to")
    return range(start, end + 1) if isinstance(start, int) and isinstance(end, int) else range(0)


# --- how much, and of what -------------------------------------------------------------------------------------------


def wanted(garden: Record, plan: Record) -> list[str]:
    """Check the plan against what the household asked for and what it won't eat."""
    planted = {planting["crop"] for planting in plan["plantings"]}
    left = {entry.get("crop") for entry in plan.get("left_out", []) if entry.get("why")}
    found = [
        f"{crop} was asked for; plant it, or put it in 'left_out' with the reason"
        for crop in garden["wants"]
        if crop not in planted | left
    ]
    found += [f"{crop} is planted, and nobody here eats it" for crop in garden.get("dislikes", []) if crop in planted]
    found += [f"{crop} is both planted and left out" for crop in sorted(planted & left)]
    return found


def courgettes(garden: Record, plan: Record) -> list[str]:
    """Check that there is no more than one courgette plant for every two people."""
    most = (garden["people"] + 1) // 2
    count = sum(planting["plants"] for planting in plan["plantings"] if planting["crop"] == "courgette")
    return [f"{count} courgette plants for {garden['people']} people; {most} is plenty"] if count > most else []


def salads(_garden: Record, plan: Record) -> list[str]:
    """Check that lettuce comes in three or more sowings, two to four weeks apart."""
    fewest, soonest, latest = 3, 2, 4
    weeks = sorted(planting["out"] for planting in plan["plantings"] if planting["crop"] == "lettuce")
    if not weeks:
        return []
    found = []
    if len(weeks) < fewest:
        found.append(f"lettuce goes out {len(weeks)} times; it needs {fewest} or more")
    for one, after in itertools.pairwise(weeks):
        if not soonest <= after - one <= latest:
            found.append(f"lettuce goes out in weeks {one} and {after}; leave {soonest} to {latest} weeks between them")
    return found


def varieties(_garden: Record, plan: Record) -> list[str]:
    """Look at the varieties of each crop that is planted again and again."""
    grown: dict[str, list[str]] = defaultdict(list)
    for planting in plan["plantings"]:
        grown[planting["crop"]].append(planting["variety"].strip().lower())
    return [
        f"all {len(names)} plantings of {crop} are {names[0]!r}; use a second variety for one of them"
        for crop, names in grown.items()
        if len(names) >= 3 and len(set(names)) == 1  # ruff: ignore[magic-value-comparison]
    ]


def reasons(_garden: Record, plan: Record) -> list[str]:
    """Check that each planting says why it is there, in a line the gardener will read."""
    found = []
    for planting in plan["plantings"]:
        words = len(planting["why"].split())
        if not words:
            found.append(f"{label(planting)}: 'why' is empty")
        elif words > WHY_WORDS:
            found.append(f"{label(planting)}: 'why' has {words} words; {WHY_WORDS} is the most")
    return found


CHECKS = (
    methods,
    spacing,
    room,
    shares,
    sun,
    climbers,
    neighbours,
    rotation,
    sowing,
    timing,
    listed,
    gaps,
    wanted,
    courgettes,
    salads,
    varieties,
    reasons,
)


def problems(garden: Record, plan: Record) -> list[str]:
    """Run every check; the later ones only when both files have the right shape."""
    found = shape_garden(garden) or shape_plan(garden, plan)
    if found:
        return found
    return [line for check in CHECKS for line in check(garden, plan)]


def main(argv: list[str] | None = None) -> int:
    """Check the two files named on the command line."""
    parser = argparse.ArgumentParser(description="Check a garden plan against the garden it is for.")
    parser.add_argument("garden", type=Path, help="garden.json, what there is to work with")
    parser.add_argument("plan", type=Path, help="plan.json, what was planned")
    args = parser.parse_args(argv)
    try:
        found = problems(load(args.garden), load(args.plan))
    except Stop as stop:
        sys.stdout.write(f"check-plan: {stop}\n")
        return 2
    sys.stdout.write("".join(f"- {line}\n" for line in found) or "OK\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
