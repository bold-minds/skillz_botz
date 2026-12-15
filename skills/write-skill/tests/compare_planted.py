#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["markdown-it-py==4.3.0"]
# ///
"""Compare a finished run of write-skill with what was planted in its made-up old skill.

Usage (the first line runs it through uv, which fetches the pinned Python and markdown-it-py):
    compare_planted.py <planted.json> <sources> <out>

planted.json gives, for each kind, a list of rules as `{"file", "line", "rule"}`, the file by its path in the old skill;
`twice` and `contradicts` give pairs of them. <sources> is the run's working folder and <out> the new skill's.

- `script_only`: a rule of the new skill's rules.json checks it.
- `steps`, `push`: it was dropped.
- `twice`: it was kept, and the new skill says it once.
- `contradicts`: a rule of the pair was kept with a question.

A .md file's rule is found by its words, the row's own. A .py file's is found by its line, since Claude words it anew:
it may be listed at that line's statement, at a constant the statement reads, or where its value is used.

Prints a line per planted rule or pair, `ok` or `FAIL`, with the rows found for it, to be read; then `FAILS: <n>`.
Exits 0 at `FAILS: 0`, else 1.
"""

import argparse
import ast
import itertools
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from tools import list_rules

if TYPE_CHECKING:
    from collections.abc import Callable

    type Ruled = dict[str, Any]  # a row with its ruling's fields

KEPT = ("teach", "check")


def span(node: ast.stmt) -> range:
    """Give a statement's lines."""
    return range(node.lineno, node.end_lineno + 1)


def same_rule(script: str, line: int) -> set[int]:
    """Find the lines where a script's rule may be listed, from the one that holds it.

    They are the lines of its statement. A rule may be listed at its value or where the value is used, so to them come
    each constant the statement reads or, when it only names a value, each statement that reads the name.
    """
    tree = ast.parse(script)
    spans = [span(node) for node in ast.walk(tree) if isinstance(node, ast.stmt)]
    whole = range(1, len(script.splitlines()) + 1)
    within = next((span(node) for _, node in list_rules.functions(tree) if line in span(node)), whole)

    def statement(number: int) -> range:
        return min((each for each in spans if number in each), key=len)

    own = statement(line)
    lines = set(own)
    for value in (node for node in ast.walk(tree) if isinstance(node, ast.Assign)):
        is_constant = value in tree.body or (value.lineno in within and isinstance(value.value, ast.Constant))
        name = ast.unparse(value.targets[0])
        used = {node.lineno for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == name} & set(within)
        if span(value) == own:
            lines |= {number for use in used for number in statement(use)}
        elif is_constant and used & set(own):
            lines |= set(span(value))
    return lines


def found(ruled: list[Ruled], old: Path, spot: dict[str, Any]) -> list[Ruled]:
    """Find the rows a planted rule gave."""
    source = f"old:{spot['file']}"
    if spot["file"].endswith(".md"):
        return [row for row in ruled if (row["source"], row["text"]) == (source, spot["rule"])]
    lines = same_rule((old / spot["file"]).read_text(encoding="utf-8"), spot["line"])
    return [row for row in ruled if row["source"].startswith(f"{source}:") and row["line"] in lines]


def is_dropped(rows: list[Ruled]) -> bool:
    """Tell whether one of the rows was dropped."""
    return any(row["goes_to"] == "drop" for row in rows)


def is_asked(one: list[Ruled], other: list[Ruled]) -> bool:
    """Tell whether one of the pair's rows was kept with a question."""
    return any(row["goes_to"] in KEPT and "question" in row for row in one + other)


def is_said_once(one: list[Ruled], other: list[Ruled]) -> bool:
    """Tell whether the pair was kept, and no two lines of the new skill, nor two of its rules, say it."""
    return any(
        {first["goes_to"], second["goes_to"]} != {"drop"}
        and (first["goes_to"] != second["goes_to"] or place(first) == place(second))
        for first, second in itertools.product(one, other)
    )


def place(row: Ruled) -> tuple[object, ...]:
    """Give where the new skill says a kept row: its rule, or its file and the line there."""
    return (row.get("rule"),) if row["goes_to"] == "check" else (row.get("file", "SKILL.md"), row.get("says"))


def compare(planted: dict[str, list[Any]], sources: Path, out: Path) -> list[str]:
    """Hold each planted rule, or pair, to what its kind asks; gives a line for each, starting `ok` or `FAIL`."""
    rows, rulings, rules = (
        json.loads(path.read_text(encoding="utf-8"))
        for path in (sources / "sentences.json", sources / "rulings.json", out / "rules.json")
    )
    ids = {rule["id"] for rule in rules}
    # a script's row has the old script's `line`, and a ruling the new skill's
    ruled = [{"says": rulings[row["id"]].get("line")} | rulings[row["id"]] | row for row in rows]
    holds: dict[str, Callable[..., bool]] = {
        "script_only": lambda rows: any(row["goes_to"] == "check" and row.get("rule") in ids for row in rows),
        "steps": is_dropped,
        "twice": is_said_once,
        "contradicts": is_asked,
        "push": is_dropped,
    }
    lines = []
    for kind, held in holds.items():
        for entry in planted[kind]:
            spots = entry if isinstance(entry, list) else [entry]
            at = [found(ruled, sources / "old", spot) for spot in spots]
            told = " | ".join(
                f"{spot['file']}:{spot['line']} {spot['rule']} -> "
                + ("; ".join(f"{row['id']} {row['goes_to']}: {row['text']}" for row in rows) or "no row")
                for spot, rows in zip(spots, at, strict=True)
            )
            lines.append(f"{'ok' if held(*at) else 'FAIL'} {kind}: {told}")
    return lines


def main(argv: list[str] | None = None) -> int:
    """Compare the run named on the command line and print the lines; 0 when every planted rule holds, else 1."""
    parser = argparse.ArgumentParser(description="Compare a run of write-skill with what was planted in its old skill.")
    parser.add_argument("planted", type=Path, help="the planted.json beside the old skill")
    parser.add_argument("sources", type=Path, help="the run's working folder")
    parser.add_argument("out", type=Path, help="the new skill's folder")
    args = parser.parse_args(argv)
    lines = compare(json.loads(args.planted.read_text(encoding="utf-8")), args.sources, args.out)
    fails = sum(line.startswith("FAIL") for line in lines)
    sys.stdout.write("".join(f"{line}\n" for line in lines) + f"FAILS: {fails}\n")
    return int(bool(fails))


if __name__ == "__main__":
    sys.exit(main())
