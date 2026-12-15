#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["markdown-it-py==4.3.0"]
# ///
"""List a skill's sources and its old skill as rows, so each gets a ruling.

Usage (the first line runs it through uv, which fetches the pinned Python and markdown-it-py):
    list_rules.py <sources> <out>

<sources> is write-skill's working folder, made when it isn't there: the owner's words, in any .md or .txt file at its
top, and what each run leaves. <out> is the skill's folder. When the first run finds a skill in it, it copies it to
<sources>/old, and every run lists the old skill from there. In <plugin>/.sources, the working folder gets a .gitignore
that keeps it out of git.

Writes <sources>/sentences.json, a list of rows `{"id", "source", "text"}`, and prints the count. A row's source is
its file, an old skill's after `old:`. Hidden files are left out, and so are the old skill's folders config/sort.json
skips.

A file of the owner's words, or a .md file of the old skill, gives a row for each sentence of its prose and of its
frontmatter's lines, for each `#` heading and code block as written, and for each other line that holds a letter or a
digit, such as a table's. A sentence ends at a word that ends in `.`, `!` or `?`, unless the word is one of
config/sort.json's abbreviations. The frontmatter's `hooks:` give no row: every skill gets its hook anew.

A script of the old skill, which is a .py file, one that starts `#!`, or any other file in `scripts/`, gives a row for
each of its rules in <sources>/old-rules.json, which work-scripts.md has Claude write; the row has the rule's `line`
and `reads` too, and its source is `old:<unit>`. Each part of a script that file has to cover is a unit, written to
<sources>/old-units.json as `{"unit", "from", "to", "doc"}`: `<file>:` for the whole, and `<file>:<function>` or
`<file>:<Class>.<method>` for each one a .py file holds. Any other file of the old skill gives one row, naming it.

A row listed on an earlier run keeps its id, and <sources>/rulings.json keeps its ruling and its `settings`; rulings
for rows no longer listed are taken out.

Stops, writing nothing, when <sources> holds a file that is neither words nor a run's, or sits inside <out>; when <out>
isn't named action-object or isn't in a plugin's skills folder; when there is no row to list; or when a file of words
isn't UTF-8 text.
"""

import argparse
import ast
import itertools
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from markdown_it import MarkdownIt

CONFIG: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parent / "config" / "sort.json").read_text(encoding="utf-8")
)
# what the runs leave in the working folder, beside the owner's words
SENTENCES, RULINGS, UNITS, OLD_RULES, DROPPED, OLD = OURS = (
    "sentences.json",
    "rulings.json",
    "old-units.json",
    "old-rules.json",
    "dropped.md",
    "old",
)
SETTINGS = "settings"  # beside the rulings: the model and effort the skill runs on
WORDS = (".md", ".txt")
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


def functions(node: ast.AST, within: str = "") -> list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]]:
    """Find each function under a node, with its name, a method's as `Class.name`; one inside another is part of it."""
    found: list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]] = []
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
            found.append((within + child.name, child))
        else:
            found += functions(child, f"{within}{child.name}." if isinstance(child, ast.ClassDef) else within)
    return found


def units(name: str, script: Path) -> list[dict[str, Any]]:
    """List the parts of an old script its rules have to cover: the whole, then each function Python finds in it."""
    text = script.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(text if script.suffix == ".py" else "")
    except SyntaxError, ValueError:
        tree = ast.parse("")  # Python can't read it, so it is one part
    parts = [("", 1, len(text.splitlines()), tree)]
    parts += [(function, node.lineno, node.end_lineno, node) for function, node in functions(tree)]
    return [
        {"unit": f"{name}:{part}", "from": start, "to": end, "doc": (ast.get_docstring(node) or "").partition("\n")[0]}
        for part, start, end, node in parts
    ]


def old_files(old: Path) -> tuple[dict[str, Path], dict[str, Path]]:
    """Find the old skill's files, each by its path in it, in name order: its scripts, and the others."""
    scripts, others = {}, {}
    for path in sorted(path for path in old.rglob("*") if path.is_file()):
        name = path.relative_to(old)
        if set(name.parts[:-1]) & set(CONFIG["old_skipped"]) or any(part.startswith(".") for part in name.parts):
            continue
        is_script = path.suffix == ".py" or name.parts[0] == "scripts" or path.read_bytes().startswith(b"#!")
        (scripts if is_script and path.suffix != ".md" else others)[name.as_posix()] = path
    return scripts, others


def read(path: Path) -> list[str]:
    """Cut a file of words into the texts that each get a row.

    Raises:
        ValueError: It isn't UTF-8 text.

    """
    try:
        return texts(path.read_text("utf-8-sig"))
    except UnicodeDecodeError as error:
        message = f"{path} isn't UTF-8 text"
        raise ValueError(message) from error


def listing(sources: Path, others: dict[str, Path], before: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """List the owner's words, then the old skill's files that aren't scripts, then its scripts' rules, a row per text.

    A row's id is the one it had in `before`, or the next new one.
    """
    words = [path for path in sorted(sources.glob("[!.]*")) if path.suffix in WORDS and path.name != DROPPED]
    found: list[dict[str, Any]] = [{"source": path.name, "text": text} for path in words for text in read(path)]
    for name, path in others.items():
        said = read(path) if path.suffix == ".md" else [f"The file {name}"]
        found += [{"source": f"{OLD}:{name}", "text": text} for text in said]
    rules = [rule for rule in load(sources / OLD_RULES, list) if isinstance(rule, dict)]
    found += [
        {
            "source": f"{OLD}:{rule.get('unit')}",
            "text": rule["rule"],
            "line": rule.get("line"),
            "reads": rule.get("reads"),
        }
        for rule in rules
        if isinstance(rule.get("rule"), str)
    ]
    kept: dict[tuple[str, str], list[str]] = {}
    for row in before:
        kept.setdefault((row["source"], row["text"]), []).append(row["id"])
    last = max((int(row["id"][1:]) for row in before), default=0)
    rows = []
    for row in found:
        ids = kept.get((row["source"], row["text"]), [])
        if not ids:
            last += 1
            ids = [f"R{last}"]
        rows.append({"id": ids.pop(0)} | row)
    return rows


def misplaced(sources: Path, out: Path) -> str:
    """Find what the sources folder holds, or sits in, that it must not, or a skill's folder that isn't named right.

    Gives the line saying so, or nothing.
    """
    extra = sorted(path.name for path in sources.glob("[!.]*") if path.suffix not in WORDS and path.name not in OURS)
    if extra:
        return f"{sources} holds {', '.join(extra)}; it takes only .md and .txt files, so take them out"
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


def save(path: Path, value: object) -> None:
    """Write a JSON file for Claude and the next run to read."""
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def list_all(sources: Path, out: Path) -> str:
    """Write the old skill's copy, its scripts' units, the rows and their rulings; gives the line saying how many.

    Raises:
        ValueError: The listing stops, and why; nothing is written.

    """
    if stop := misplaced(sources, out):
        raise ValueError(stop)
    old, before = sources / OLD, load(sources / RULINGS, dict)
    is_first = not old.exists() and not (sources / SENTENCES).exists()  # later, <out> holds what write-skill wrote
    scripts, others = old_files(out if is_first else old)
    rows = listing(sources, others, load(sources / SENTENCES, list))
    if not rows:
        stop = f"{out} holds no skill and {sources} no words; say there, in a .md file, what the skill is for"
        raise ValueError(stop)
    parts = [unit for name, script in scripts.items() for unit in units(name, script)]
    sources.mkdir(parents=True, exist_ok=True)
    ignore = sources / ".gitignore"
    if sources.resolve().parent == out.resolve().parents[1] / ".sources" and not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8")  # the owner's words never go in a public repo
    if is_first and out.is_dir():
        shutil.copytree(out, old)
    rulings = {row["id"]: before[row["id"]] for row in rows if row["id"] in before}
    settings = {SETTINGS: before[SETTINGS]} if SETTINGS in before else {}
    save(sources / UNITS, parts)
    save(sources / SENTENCES, rows)
    save(sources / RULINGS, settings | rulings)
    return f"{len(rows)} rows in {sources / SENTENCES}, {len(rulings)} already ruled"


def main(argv: list[str] | None = None) -> int:
    """List the folders named on the command line into the working folder; 0 when written, 1 when it stops."""
    parser = argparse.ArgumentParser(description="List a skill's sources and its old skill as rows.")
    parser.add_argument("sources", type=Path, help="the working folder, holding the owner's words in .md or .txt files")
    parser.add_argument("out", type=Path, help="the skill's folder, holding the old skill when there is one")
    args = parser.parse_args(argv)
    try:
        told, code = list_all(args.sources, args.out), 0
    except ValueError as error:
        told, code = str(error), 1
    sys.stdout.write(f"list-rules: {told}\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
