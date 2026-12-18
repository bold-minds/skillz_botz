# Copyright 2026 Bold Minds
"""Where each ruling puts its row in the written skill, and how rulings carry over to a later run."""

import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

WHERE = ("line", "rule")  # the fields of a ruling that say where the skill states its row
GONE = "its words were taken out"  # the reason given when a row is gone but the skill still says it
TAKE_OUT = {"goes_to": "drop", "reason": GONE, "question": "The skill still said it. Pick: take it out"}


def places(ruling: object) -> set[tuple[str, str]]:
    """Return where a ruling puts its row in the skill: a file and the line in it, and rules.json and the rule's id."""
    if not isinstance(ruling, dict):
        return set()
    line, rule = str(ruling.get("line", "")).strip(), ruling.get("rule")
    named = {(str(ruling.get("file", "SKILL.md")), line)} if line else set()
    return named | ({("rules.json", json.dumps(rule))} if rule else set())


def holds(out: Path, file: str, words: str) -> bool:
    """Return whether a file of the skill contains the words, as a whole line or, in rules.json, as a quoted id."""
    try:
        text = (out / file).read_text(encoding="utf-8")
    except OSError, ValueError:
        return False
    return words in (text if file == "rules.json" else map(str.strip, text.splitlines()))


def still_said(out: Path, ruled: dict[str, Any]) -> set[str]:
    """Find the ids of dropped rows the skill still says, at a place their ruling names and no kept row's does."""
    dropped = {row for row, ruling in ruled.items() if isinstance(ruling, dict) and ruling.get("goes_to") == "drop"}
    kept = {place for row in ruled.keys() - dropped for place in places(ruled[row])}
    return {row for row in dropped if any(holds(out, *place) for place in places(ruled[row]) - kept)}


def carried(
    out: Path, rows: list[dict[str, Any]], before: list[dict[str, Any]], ruled: dict[str, Any]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Add each row that is gone but still said in the skill, ruled `drop`; return the rows and the rulings.

    A row whose words were taken out and then came back gets ruled again, so it starts with no ruling. A row that shares
    its line or rule with a row that went since the last run loses that line or rule, so the place gets written again
    without the other row's words. A dropped row the owner put back, which still has its `reason`, loses its question.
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
            ruling.pop("question", None)  # the owner put the row back, which settles the question of dropping it
    said = still_said(out, stand | gone)
    return (
        [*rows, *(row for row in before if row["id"] in gone.keys() & said)],
        stand | {row: ruling for row, ruling in gone.items() if row in said},
    )
