# Copyright 2026 Bold Minds
"""Where rulings have the written skill say their rows, and how rulings are carried over to a later run."""

import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

WHERE = ("line", "rule")  # in a ruling, what the skill says its row with
GONE = "its words were taken out"  # why a row the skill still says is dropped
TAKE_OUT = {"goes_to": "drop", "reason": GONE, "question": "The skill still said it. Pick: take it out"}


def places(ruling: object) -> set[tuple[str, str]]:
    """Give where a ruling has the skill say its row: a file and the line there, rules.json and the rule's id."""
    if not isinstance(ruling, dict):
        return set()
    line, rule = str(ruling.get("line", "")).strip(), ruling.get("rule")
    named = {(str(ruling.get("file", "SKILL.md")), line)} if line else set()
    return named | ({("rules.json", json.dumps(rule))} if rule else set())


def holds(out: Path, file: str, words: str) -> bool:
    """Tell whether a file of the skill has some words: a whole line or, in rules.json, a quoted id."""
    try:
        text = (out / file).read_text(encoding="utf-8")
    except OSError, ValueError:
        return False
    return words in (text if file == "rules.json" else map(str.strip, text.splitlines()))


def still_said(out: Path, ruled: dict[str, Any]) -> set[str]:
    """Find the dropped rows the skill still says, by their ids: where their rulings name, and no kept row's does."""
    dropped = {row for row, ruling in ruled.items() if isinstance(ruling, dict) and ruling.get("goes_to") == "drop"}
    kept = {place for row in ruled.keys() - dropped for place in places(ruled[row])}
    return {row for row in dropped if any(holds(out, *place) for place in places(ruled[row]) - kept)}


def carried(
    out: Path, rows: list[dict[str, Any]], before: list[dict[str, Any]], ruled: dict[str, Any]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Add to the rows each one that is gone though the skill still says it, ruled `drop`; gives them and the rulings.

    A row whose words were taken out and came back is ruled anew, so it has none. A row that shares its line or rule
    with one that went since the last run loses its own, so that place is written again without the other's words. A
    dropped row the owner put back, which still has its `reason`, loses its question.
    """
    ids = {row["id"] for row in rows}
    back = {row for row, ruling in ruled.items() if isinstance(ruling, dict) and ruling.get("reason") == GONE}
    gone = {
        row["id"]: ruled[row["id"]] | TAKE_OUT
        for row in before
        if row["id"] not in ids and places(ruled.get(row["id"]))
    }
    shared = {place for row, ruling in gone.items() if row not in back for place in places(ruling)}
    stand = {
        row: {name: value for name, value in ruling.items() if name not in WHERE} if places(ruling) & shared else ruling
        for row, ruling in ruled.items()
        if row in ids - back
    }
    for ruling in stand.values():
        if isinstance(ruling, dict) and "reason" in ruling and ruling.get("goes_to") != "drop":
            ruling.pop("question", None)  # the owner put the row back, which answers why it was dropped
    said = still_said(out, stand | gone)
    return (
        [*rows, *(row for row in before if row["id"] in gone.keys() & said)],
        stand | {row: ruling for row, ruling in gone.items() if row in said},
    )
