#!/usr/bin/env -S uv run --no-project --python 3.14 python
# Copyright 2026 Bold Minds
"""List every sentence of a skill's sources as a row to rule, so no rule is lost in prose.

Usage:
    list_rules.py <sources folder> <skill folder>

The sources folder holds the job (config/sort.json's `job_file`) and the owner's words in any other .md file. Each
sentence, list item, table row and code block of those files becomes a row of `<sources>/rulings.json`. On the first
run, when that file isn't there yet, the skill folder's .md files (outside its tests) and its rules.json's rules become
rows too, with sources starting `old:`: they are the skill as it was before it was rewritten. They are also kept as
listed, under `old`, for a check to find any row of theirs that goes missing.

Run again, it keeps every row's ruling: a sentence still in the sources keeps its row, a new one gets a new row, one no
longer there loses its row. Rows from the old skill and rows added by hand stay.

Prints `list-rules: <n> rows, <k> new, <m> to rule`, or `Missing: sources: ...` and exits 1.
"""

import json
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
CONFIG: dict[str, Any] = json.loads((HERE / "config" / "sort.json").read_text(encoding="utf-8"))
LIST_MARKER = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
TABLE_SEPARATOR = re.compile(r"^\s*\|?[\s:|-]+\|[\s:|-]*$")
SENTENCE_END = re.compile(r"(?<=[.!?])[\"')\]]*\s+(?=[A-Z\"'`*(\[])")
ENDED = re.compile(r"[.!?:][\"')\]`*]*$")  # a line ending a sentence: the next line starts its own block
MISSING = "Missing: sources: a folder holding {job}, what the skill does and when it is used"


def blocks(text: str) -> list[tuple[int, str]]:
    """Cut a markdown file into blocks: a paragraph, a list item, a table row, a code block, a frontmatter line.

    Headings, blank lines and table separators are left out, and so is a table's header row. A line that ends a
    sentence ends its block, so a file with a rule on each line gives each its own line number; a line wrapped
    mid-sentence joins the next.

    Returns:
        Each block's first line number and its text.

    """
    lines = text.splitlines()
    found: list[tuple[int, list[str]]] = []
    current: list[str] | None = None
    fence: list[str] | None = None
    start = 0
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
        found += [(i + 1, [lines[i]]) for i in range(1, end) if lines[i].strip()]
        start = end + 1
    for number in range(start, len(lines)):
        line = lines[number]
        stripped = line.strip()
        if fence is not None:
            fence.append(line)
            if stripped.startswith("```"):
                fence = None
            continue
        if stripped.startswith("```"):
            fence = [line]
            found.append((number + 1, fence))
            current = None
        elif not stripped or stripped.startswith("#") or TABLE_SEPARATOR.match(line):
            current = None
        elif stripped.startswith("|"):
            follows = lines[number + 1] if number + 1 < len(lines) else ""
            if not TABLE_SEPARATOR.match(follows):
                found.append((number + 1, [stripped]))
            current = None
        elif LIST_MARKER.match(line) or current is None or ENDED.search(current[-1]):
            current = [LIST_MARKER.sub("", line).removeprefix("> ").strip()]
            found.append((number + 1, current))
        else:
            current.append(stripped.removeprefix("> "))
    return [(number, "\n".join(part)) for number, part in found]


def sentences(text: str) -> list[str]:
    """Split a block into sentences; a code block or a table row stays whole.

    Returns:
        The sentences, each on one line.

    """
    if text.lstrip().startswith(("```", "|")):
        return [text]
    joined = " ".join(text.split())
    return [part for part in SENTENCE_END.split(joined) if part]


def rows_of(path: Path, name: str) -> list[dict[str, str]]:
    """List a markdown file's sentences as rows.

    Returns:
        A row per sentence, its source `<name>:<line>`.

    """
    return [
        {"source": f"{name}:{number}", "text": sentence}
        for number, block in blocks(path.read_text(encoding="utf-8"))
        for sentence in sentences(block)
    ]


def source_rows(sources: Path) -> list[dict[str, str]]:
    """List the sources folder's rows: the job's first, then each other .md file's, by name.

    Returns:
        The rows.

    """
    job = sources / CONFIG["job_file"]
    files = [job, *sorted(p for p in sources.glob("*.md") if p != job)]
    return [row for path in files for row in rows_of(path, path.name)]


def old_rows(skill: Path) -> list[dict[str, str]]:
    """List the rules of the skill as it is: its .md files' sentences and its rules.json's rules.

    Returns:
        The rows, each source starting with config/sort.json's `old_prefix`.

    """
    prefix = CONFIG["old_prefix"]
    if not skill.is_dir():
        return []
    skipped = set(CONFIG["old_skipped_folders"])
    found = [
        row
        for path in sorted(skill.rglob("*.md"))
        if not skipped & set(path.relative_to(skill).parts[:-1])
        for row in rows_of(path, f"{prefix}{path.relative_to(skill).as_posix()}")
    ]
    rules = skill / "rules.json"
    if rules.is_file():
        entries = json.loads(rules.read_text(encoding="utf-8"))
        found += [
            {"source": f"{prefix}rules.json:{entry.get('id', '')}", "text": str(entry.get("rule", ""))}
            for entry in entries
            if isinstance(entry, dict) and entry.get("rule")
        ]
    return found


def file_of(source: str) -> str:
    """Give the file part of a row's source: `words.md:12` is `words.md`.

    Returns:
        The source without its line number.

    """
    return source.rpartition(":")[0] or source


def merge(kept: list[dict[str, str]], listed: list[dict[str, str]], *, first: bool) -> tuple[list[dict[str, str]], int]:
    """Keep the rulings of rows still in the sources, add rows for new sentences, drop rows for sentences gone.

    Returns:
        The rows, and how many are new.

    """
    old_prefix, listed_prefix = CONFIG["old_prefix"], CONFIG["listed_prefix"]
    blank = dict.fromkeys(CONFIG["row_fields"], "")
    by_key: dict[tuple[str, str], list[dict[str, str]]] = {}
    for r in kept:
        if r.get("id", "").startswith(listed_prefix):
            by_key.setdefault((file_of(r["source"]), r["text"]), []).append(r)
    numbers = [int(r["id"][len(listed_prefix) :]) for r in kept if r.get("id", "")[len(listed_prefix) :].isdigit()]
    next_number = max(numbers, default=0) + 1
    rows, new = [], 0
    for row in listed:
        same = by_key.get((file_of(row["source"]), row["text"]), [])
        old = same.pop(0) if same else None  # a sentence written twice keeps a ruling for each
        if old is not None:
            rows.append({**blank, **old, "source": row["source"]})
            continue
        rows.append({**blank, **row, "id": f"{listed_prefix}{next_number}"})
        next_number += 1
        new += 1
    # rows from the old skill (listed on the first run) and rows added by hand stay as they are
    rows += [
        {**blank, **r}
        for r in kept
        if not first and (r.get("source", "").startswith(old_prefix) or not r.get("id", "").startswith(listed_prefix))
    ]
    return rows, new


def main(argv: list[str] | None = None) -> int:
    """List the rows and write them to the sources folder's rulings file.

    Returns:
        0 when written, 1 when the sources folder is missing or short.

    """
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:  # ruff: ignore[magic-value-comparison]: the two folders
        sys.stdout.write("usage: list_rules.py <sources folder> <skill folder>\n")
        return 1
    sources, skill = Path(args[0]), Path(args[1])
    if not (sources / CONFIG["job_file"]).is_file():
        sys.stdout.write(MISSING.format(job=CONFIG["job_file"]) + "\n")
        return 1
    path = sources / CONFIG["rulings_file"]
    first = not path.is_file()
    data = {} if first else json.loads(path.read_text(encoding="utf-8"))
    old = old_rows(skill) if first else data.get("old", [])
    rows, new = merge(data.get("rows", []), source_rows(sources) + (old if first else []), first=first)
    # `old` keeps the old skill's sentences as listed, so a check can tell when one of their rows is lost
    text = json.dumps({"rows": rows, "old": old}, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")
    to_rule = sum(1 for row in rows if not row.get("goes_to"))
    sys.stdout.write(f"list-rules: {len(rows)} rows, {new} new, {to_rule} to rule\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
