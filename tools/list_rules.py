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
`{"id", "source", "text"}`, and prints the count. A row's source is its file, an old skill's after `old:`. Hidden
files are left out, and so are the old skill's folders config/sort.json skips.

A .md file gives a row for each sentence of its prose and of its frontmatter's lines, for each `#` heading and code
block as written, and for each other line that holds a letter or a digit, such as a table's. A sentence ends at a
word that ends in `.`, `!` or `?`, unless the word is one of config/sort.json's abbreviations. Any other file of the
old skill gives one row, naming it.

The frontmatter's `hooks:` give no row: every skill gets its hook anew.

A row listed on an earlier run keeps its id, and <sources>/rulings.json keeps its ruling and its `settings`; rulings
for rows no longer listed are taken out.

Stops, writing nothing, when <sources> holds anything but .md files or sits inside <out>, when <out> isn't named
action-object or isn't in a plugin's skills folder, when job.md gives no row, or when a .md file isn't UTF-8 text.
"""

import argparse
import itertools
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
SETTINGS = "settings"  # beside the rulings: the model and effort the skill runs on
MARKDOWN = MarkdownIt("commonmark").enable("table").disable("html_block")
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---(?:\n|\Z)", re.DOTALL)
HOOKS = re.compile(r"^hooks:.*\n?(?:[ \t].*\n?)*", re.MULTILINE)  # in the frontmatter, with the lines under it
NAME = re.compile(r"[a-z]+-[a-z]+")  # a skill's folder: two words, action-object
WHOLE = ("fence", "code_block")  # the blocks that are one row, as written
CELL = ("th_open", "td_open")


def sentences(prose: str) -> list[str]:
    """Split prose into its sentences, in order, each with its closing marks."""
    found: list[str] = []
    words: list[str] = []
    for word in prose.split():
        words.append(word)
        marks = itertools.takewhile(lambda mark: not mark.isalnum(), reversed(word))
        if any(mark in ".!?" for mark in marks) and not word.rstrip(",;:").endswith(tuple(CONFIG["abbreviations"])):
            found.append(" ".join(words))
            words = []
    return [*found, " ".join(words)]


def texts(markdown: str) -> list[str]:
    """Cut a markdown file into the texts that each get a row, losing no line but the frontmatter's hooks.

    In order: the sentences of each block of prose, each `#` heading and code block as written, and each line no
    block claims.
    """
    # each line of the frontmatter is made a block
    markdown = FRONTMATTER.sub(lambda front: HOOKS.sub("", front[1]).replace("\n", "\n\n") + "\n\n", markdown)
    lines = markdown.splitlines()
    found = {number: [line.strip()] for number, line in enumerate(lines)}  # a line is a row until a block claims it
    opener, marks = "", ""  # the token before this one, which opens its block: its type, and the marks that made it
    for token in MARKDOWN.parse("\n".join(lines)):
        start, end = token.map or (0, 0)
        if token.type in WHOLE or (token.type == "inline" and marks.startswith("#")):
            claimed = ["\n".join(lines[start:end]).strip()]
        elif token.type == "inline" and opener not in CELL:
            claimed = sentences(token.content)
        else:
            claimed = None
        if claimed is not None:  # the block's first line takes its rows, its other lines none
            found |= {number: claimed if number == start else [] for number in range(start, end)}
        opener, marks = token.type, token.markup
    rows = [text for claimed in found.values() for text in claimed]
    return [text for text in rows if any(map(str.isalnum, text))]


def listing(sources: Path, out: Path, before: list[dict[str, str]]) -> list[dict[str, str]]:
    """List the sources' .md files, then the old skill's files, each in name order, a row per text.

    A row is its id, the one it had in `before` or the next new one; its source; its text.

    Raises:
        ValueError: A .md file isn't UTF-8 text.

    """
    files = [(path.name, path) for path in sorted(sources.glob("[!.]*.md"))]
    for path in sorted(path for path in out.rglob("*") if path.is_file()):
        name = path.relative_to(out)
        if not (set(name.parts[:-1]) & set(CONFIG["old_skipped"]) or any(part.startswith(".") for part in name.parts)):
            files.append((OLD + name.as_posix(), path))
    kept: dict[tuple[str, str], list[str]] = {}
    for row in before:
        kept.setdefault((row["source"], row["text"]), []).append(row["id"])
    last = max((int(row["id"][1:]) for row in before), default=0)
    rows = []
    for source, path in files:
        try:
            found = texts(path.read_text("utf-8-sig")) if path.suffix == ".md" else [f"The file {source[len(OLD) :]}"]
        except UnicodeDecodeError as error:
            message = f"{path} isn't UTF-8 text"
            raise ValueError(message) from error
        for text in found:
            ids = kept.get((source, text), [])
            if not ids:
                last += 1
                ids = [f"R{last}"]
            rows.append({"id": ids.pop(0), "source": source, "text": text})
    return rows


def misplaced(sources: Path, out: Path) -> str:
    """Find what the sources folder holds, or sits in, that it must not, or a skill's folder that isn't named right.

    Gives the line saying so, or nothing.
    """
    ours = {SENTENCES, RULINGS}
    extra = sorted(path.name for path in sources.glob("[!.]*") if path.suffix != ".md" and path.name not in ours)
    if extra:
        return f"{sources} holds {', '.join(extra)}; it takes only .md files, so take them out"
    if sources.resolve().is_relative_to(out.resolve()):
        return f"{sources} is inside {out}; keep the sources outside the skill's folder"
    if not NAME.fullmatch(out.resolve().name):
        return f"{out} isn't named action-object, two lowercase words and a hyphen; rename it"
    skills = out.resolve().parent
    if skills.name != "skills" or not (skills.parent / ".claude-plugin" / "plugin.json").is_file():
        return f"{out} isn't in a plugin's skills folder, where its hook is found; give <plugin>/skills/<name>"
    return ""


def load(path: Path, kind: type) -> Any:  # ruff: ignore[any-type]: a list of rows or the rulings by id
    """Read a JSON file an earlier run left; an empty `kind` when it isn't there or doesn't hold one."""
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return kind()
    return found if isinstance(found, kind) else kind()


def main(argv: list[str] | None = None) -> int:
    """Write the sentences file for the folders named on the command line; 0 when written, 1 when it stops."""
    parser = argparse.ArgumentParser(description="List a skill's sources and its old skill as rows.")
    parser.add_argument("sources", type=Path, help="the folder holding job.md and the owner's words in other .md files")
    parser.add_argument("out", type=Path, help="the skill's folder, holding the old skill when there is one")
    args = parser.parse_args(argv)
    sources, out = args.sources, args.out
    rows: list[dict[str, str]] = []
    stop = misplaced(sources, out)
    if not stop:
        try:
            rows = listing(sources, out, load(sources / SENTENCES, list))
        except ValueError as error:
            stop = str(error)
    if not stop and JOB not in {row["source"] for row in rows}:
        stop = f"{sources / JOB} must say what the skill does and when it is used"
    if stop:
        sys.stdout.write(f"list-rules: {stop}\n")
        return 1
    ids = {row["id"] for row in rows}
    before = load(sources / RULINGS, dict)
    rulings = {row: ruling for row, ruling in before.items() if row in ids}
    settings = {SETTINGS: before[SETTINGS]} if SETTINGS in before else {}
    (sources / SENTENCES).write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (sources / RULINGS).write_text(
        json.dumps(settings | rulings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    sys.stdout.write(f"list-rules: {len(rows)} rows in {sources / SENTENCES}, {len(rulings)} already ruled\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
