#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["markdown-it-py==4.3.0"]
# ///
"""List every sentence of a skill's sources and of its old skill, one row each, so each gets a ruling.

Usage (the first line runs it through uv, which fetches the pinned Python and markdown-it-py):
    list_rules.py <sources> <out>

<sources> holds job.md, what the skill does and when it is used, and the owner's words in any other .md file. <out> is
the skill's folder; when it holds a skill, that is the old skill. Writes <sources>/sentences.json, a list of rows
`{"id", "source", "text"}`, takes away any rulings.json left there, and prints the count. A row's source is its file,
an old skill's after `old:`.

What gets a row, files in name order, the sources' first:
- Each sentence of a .md file's paragraphs, list items, quotes and frontmatter lines. A sentence ends at `.`, `!` or
  `?` before a space, unless a small letter follows or it ends one of config/sort.json's abbreviations.
- Each code block, table line and HTML block of a .md file, whole, as written.
- Every other line of a .md file that holds a letter or a digit, such as a link's definition, so no line is lost.
  Only a `#` heading gets no row.
- Each other file of the old skill, by its name. Nothing in the folders config/sort.json skips, or hidden.

Stops, writing nothing, when job.md says nothing, when <sources> holds anything but .md files, or when a .md file
isn't UTF-8 text.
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
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---(?:\n|\Z)", re.DOTALL)
END = re.compile(r"[.!?](?:[^\s\w]|_)*( )(?![a-z])")  # a sentence's end, its closing marks, then the next sentence
WHOLE = ("fence", "code_block", "html_block", "tr_open")  # the blocks that are one row, as written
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
        In order: the frontmatter's and the prose's sentences; each code block, HTML block and table line whole; and
        each line no block claims.

    """
    front = FRONTMATTER.match(markdown)
    head = front[1].splitlines() if front else []
    lines = markdown[front.end() if front else 0 :].splitlines()
    # a line is its own row until a block claims it
    found = {number: [line.strip()] for number, line in enumerate(lines)}
    before, markup = "", ""  # the token before this one: its type, and the marks that made it
    for token in MARKDOWN.parse("\n".join(lines)):
        start, end = token.map or (0, 0)
        if token.type in WHOLE:
            claimed = ["\n".join(lines[start:end]).strip()]
        elif token.type == "inline" and before not in CELL:
            claimed = [] if markup.startswith("#") else sentences(" ".join(token.content.split()))
        else:
            claimed = None
        if claimed is not None:
            for number in range(start, end):
                found[number] = []
            found[start] = claimed
        before, markup = token.type, token.markup
    rows = [text for line in head for text in sentences(" ".join(line.split()))]
    rows += [text for claimed in found.values() for text in claimed]
    return [text for text in rows if any(map(str.isalnum, text))]


def read(path: Path) -> str:
    """Read a .md file.

    Returns:
        Its text.

    Raises:
        ValueError: It isn't UTF-8 text.

    """
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        message = f"{path} isn't UTF-8 text"
        raise ValueError(message) from error


def listing(sources: Path, out: Path) -> list[dict[str, str]]:
    """List the sources' sentences, then the old skill's sentences and other files.

    Returns:
        A row per text: its id, R1 up; its source; its text.

    Raises:
        ValueError: The sources hold something that isn't a .md file, or job.md says nothing.

    """
    shown = sorted(path for path in sources.glob("[!.]*") if path.name not in {SENTENCES, RULINGS})
    extra = [path.name for path in shown if path.suffix != ".md" or not path.is_file()]
    if extra:
        message = f"{sources} holds {', '.join(extra)}; it takes only .md files, so rename them or take them out"
        raise ValueError(message)
    found = [(path.name, text) for path in shown for text in texts(read(path))]
    if not any(source == JOB for source, _ in found):
        message = f"{sources / JOB} must say what the skill does and when it is used"
        raise ValueError(message)
    for path in sorted(path for path in out.rglob("*") if path.is_file()):
        name = path.relative_to(out)
        skipped = set(name.parts[:-1]) & set(CONFIG["old_skipped"]) or any(part.startswith(".") for part in name.parts)
        if not skipped:
            rows = texts(read(path)) if path.suffix == ".md" else [f"The file {name.as_posix()}"]
            found += [(OLD + name.as_posix(), text) for text in rows]
    return [{"id": f"R{number}", "source": source, "text": text} for number, (source, text) in enumerate(found, 1)]


def main(argv: list[str] | None = None) -> int:
    """Write the sentences file for the sources and the old skill named on the command line.

    Returns:
        0 when written, 1 when the listing stops.

    """
    parser = argparse.ArgumentParser(description="List every sentence of a skill's sources and its old skill.")
    parser.add_argument("sources", type=Path, help="the folder holding job.md and the owner's words in other .md files")
    parser.add_argument("out", type=Path, help="the skill's folder, holding the old skill when there is one")
    args = parser.parse_args(argv)
    try:
        rows = listing(args.sources, args.out)
    except ValueError as error:
        sys.stdout.write(f"list-rules: {error}\n")
        return 1
    path = args.sources / SENTENCES
    path.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (args.sources / RULINGS).unlink(missing_ok=True)
    sys.stdout.write(f"list-rules: {len(rows)} rows in {path}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
