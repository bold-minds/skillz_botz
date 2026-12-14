#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["markdown-it-py==4.3.0"]
# ///
"""List a skill's sources and its old skill as rows, so each gets a ruling.

Usage (the first line runs it through uv, which fetches the pinned Python and markdown-it-py):
    list_rules.py <sources> <out>

<sources> holds job.md, what the skill does and when it is used, and the owner's words in any other .md file. <out> is
the skill's folder; when it holds a skill, that is the old skill. Writes <sources>/sentences.json, a list of rows
`{"id", "source", "text"}`, takes away any rulings.json left there, and prints the count. A row's source is its file,
an old skill's after `old:`. Hidden files are left out, and so are the old skill's folders config/sort.json skips.

A .md file gives a row for each sentence of its prose, for each code block and HTML block whole, and for each other
line that holds a letter or a digit, such as a table's. Only a `#` heading gets no row. A sentence ends at `.`, `!` or
`?` before a space, unless one of a to z follows or it ends one of config/sort.json's abbreviations. Any other file of
the old skill gives one row, naming it.

Stops, writing nothing, when <sources> holds anything but .md files, or when job.md gives no row.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from markdown_it import MarkdownIt

CONFIG: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parent / "config" / "sort.json").read_text(encoding="utf-8")
)
JOB, SENTENCES, RULINGS, OLD = "job.md", "sentences.json", "rulings.json", "old:"
MARKDOWN = MarkdownIt("commonmark").enable("table")
END = re.compile(r"[.!?](?:[^\s\w]|_)*( )(?![a-z])")  # a sentence's end, its closing marks, then the next sentence
WHOLE = ("fence", "code_block", "html_block")  # the blocks that are one row, as written
CELL = ("th_open", "td_open")


def sentences(prose: str) -> list[str]:
    """Split prose into its sentences.

    Returns:
        The sentences in order, each with its closing marks.

    """
    found, start = [], 0
    for end in END.finditer(prose):
        if not prose[: end.start(1)].endswith(tuple(CONFIG["abbreviations"])):
            found.append(prose[start : end.start(1)])
            start = end.end(1)
    return [*found, prose[start:]]


def texts(markdown: str) -> list[str]:
    """Cut a markdown file into the texts that each get a row, losing no line but a `#` heading.

    Returns:
        In order: the sentences of each block of prose, each code block and HTML block whole, and each line no block
        claims.

    """
    lines = markdown.splitlines()
    found = {number: [line.strip()] for number, line in enumerate(lines)}  # a line is a row until a block claims it
    opener, marks = "", ""  # the token before this one, which opens its block: its type, and the marks that made it
    for token in MARKDOWN.parse("\n".join(lines)):
        start, end = token.map or (0, 0)
        if token.type in WHOLE:
            claimed = ["\n".join(lines[start:end]).strip()]
        elif token.type == "inline" and opener not in CELL:
            claimed = [] if marks.startswith("#") else sentences(" ".join(token.content.split()))
        else:
            claimed = None
        if claimed is not None:  # the block's first line takes its rows, its other lines none
            found |= {number: claimed if number == start else [] for number in range(start, end)}
        opener, marks = token.type, token.markup
    return [text for claimed in found.values() for text in claimed if any(map(str.isalnum, text))]


def listing(sources: Path, out: Path) -> list[dict[str, str]]:
    """List the sources' .md files, then the old skill's files, each in name order.

    Returns:
        A row per text: its id, R1 up; its source; its text.

    """
    files = [(path.name, path) for path in sorted(sources.glob("[!.]*.md"))]
    for path in sorted(path for path in out.rglob("*") if path.is_file()):
        name = path.relative_to(out)
        if not any(part in CONFIG["old_skipped"] or part.startswith(".") for part in name.parts):
            files.append((OLD + name.as_posix(), path))
    found = []
    for source, path in files:
        named = [f"The file {source.removeprefix(OLD)}"]
        found += [(source, text) for text in (texts(path.read_text("utf-8-sig")) if path.suffix == ".md" else named)]
    return [{"id": f"R{number}", "source": source, "text": text} for number, (source, text) in enumerate(found, 1)]


def main(argv: list[str] | None = None) -> int:
    """Write the sentences file for the sources and the old skill named on the command line.

    Returns:
        0 when written, 1 when it stops.

    """
    parser = argparse.ArgumentParser(description="List a skill's sources and its old skill as rows.")
    parser.add_argument("sources", type=Path, help="the folder holding job.md and the owner's words in other .md files")
    parser.add_argument("out", type=Path, help="the skill's folder, holding the old skill when there is one")
    args = parser.parse_args(argv)
    ours = {SENTENCES, RULINGS}
    extra = sorted(path.name for path in args.sources.glob("[!.]*") if path.suffix != ".md" and path.name not in ours)
    if extra:
        held = ", ".join(extra)
        sys.stdout.write(f"list-rules: {args.sources} holds {held}; it takes only .md files, so take them out\n")
        return 1
    rows = listing(args.sources, args.out)
    if not any(row["source"] == JOB for row in rows):
        sys.stdout.write(f"list-rules: {args.sources / JOB} must say what the skill does and when it is used\n")
        return 1
    path = args.sources / SENTENCES
    path.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (args.sources / RULINGS).unlink(missing_ok=True)
    sys.stdout.write(f"list-rules: {len(rows)} rows in {path}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
