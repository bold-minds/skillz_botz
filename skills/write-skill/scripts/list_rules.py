#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["markdown-it-py==4.3.0"]
# ///
"""List a skill's sources and its old skill as rows, so each row gets a ruling.

Usage (the first line runs it through uv, which fetches the pinned Python and markdown-it-py):
    list_rules.py <sources> <out>

<sources> is write-skill's working folder for one skill, and is created when it isn't there. It contains the owner's
words, in any .md or .txt file at its top level, and the files each run leaves behind. It may also contain a `failures`
folder of transcripts or outputs from real runs in which a model got the work wrong; Claude reads them, but they give
no rows. Neither does `dropped.md` nor `changes.md`, which a run writes. <out> is the skill's folder. A
skill found there before any row is ruled is copied to <sources>/old, and every later run lists the old skill from
that copy. When the working folder is in <plugin>/.sources, it gets a .gitignore that keeps it out of git before
anything else is written.

Writes <sources>/sentences.json, a list of rows `{"id", "source", "text"}`, and prints how many there are. A row's
source is the file it came from, with `old:` in front for a file of the old skill. Files of the old skill that sort.json
says to skip are left out, and the number left out is printed.

A file of the owner's words, or a .md file of the old skill, gives a row for each sentence in its prose and in its
frontmatter lines, a row for each `#` heading and code block as written, and a row for each other line that contains a
letter or a digit, such as a table line. A sentence ends at a word that ends in `.`, `!` or `?`, unless that word is one
of the abbreviations in sort.json. The frontmatter's `hooks:` give no row, because every skill gets its hook written
from scratch.

Any other file of the old skill gives one row that names it. A script also gives a row for each of its rules in
<sources>/old-rules.json, which Claude writes by following work-scripts.md. A script is a .py file, a file that starts
with `#!`, or any other file in `scripts/`. A rule's row also has the rule's `line` and `reads`, and its source is
`old:<unit>`. Each part of a script that old-rules.json has to cover is a unit, written to <sources>/old-units.json as
`{"unit", "from", "to"}`: `<file>:` for the whole file, and `<file>:<function>` or `<file>:<Class>.<method>` for each
function or method in a .py file.

A row listed by an earlier run keeps its id, and <sources>/rulings.json keeps its ruling, along with the `settings` and
the `skill` the folder is for. A row that is no longer in the sources is removed, unless the skill still says it at the
`line` or `rule` its ruling names, and no kept row's ruling names that place too. In that case it stays, ruled `drop`,
until those words are taken out of the skill.

Stops without writing anything when <out> isn't named in action-object form or isn't in a plugin's skills folder.
Stops, writing nothing but that .gitignore, in these cases: <sources> contains a file that is neither the owner's words
nor one a run wrote, is inside <out>, was used for another skill, or has lost the rows or the old skill its rulings are
for; there are no rows to list; a file of words isn't UTF-8 text; a JSON file from a run can't be read; or the old
skill can't be copied in full.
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
from rulings import carried

CONFIG: dict[str, Any] = json.loads((Path(__file__).resolve().parents[1] / "sort.json").read_text(encoding="utf-8"))
# the files runs leave in the working folder, next to the owner's words
SENTENCES, RULINGS, UNITS, OLD_RULES, DROPPED, CHANGES, OLD = RUNS_LEAVE = (
    "sentences.json",
    "rulings.json",
    "old-units.json",
    "old-rules.json",
    "dropped.md",
    "changes.md",
    "old",
)
FAILURES = "failures"  # the owner's folder of real runs that went wrong, which Claude reads but which gives no rows
OURS = (*RUNS_LEAVE, FAILURES)
# stored next to the rulings: the skill they are for, and the model and effort it runs on
BESIDE = SKILL, SETTINGS = "skill", "settings"
WORDS = (".md", ".txt")
MARKDOWN = MarkdownIt("commonmark").enable("table").disable("html_block")
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---(?:\n|\Z)", re.DOTALL)
HOOKS = re.compile(r"^hooks:.*\n?(?:[ \t].*\n?)*", re.MULTILINE)  # the frontmatter's hooks, with the lines under it
NAME = re.compile(r"[a-z]+-[a-z]+")  # a skill's folder name: two words, action then object
WHOLE = ("fence", "code_block")  # the blocks that each become one row, as written
CELL = ("th_open", "td_open")


def sentences(prose: str) -> list[str]:
    """Split prose into sentences, in order, each keeping its closing punctuation."""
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
    """Split a markdown file into the texts that each get a row, losing no line except the frontmatter's hooks.

    In order, these are the sentences of each block of prose, each `#` heading and code block as written, and each
    line that isn't part of one of those.
    """
    # turn each line of the frontmatter into its own block
    markdown = FRONTMATTER.sub(lambda front: HOOKS.sub("", front[1]).replace("\n", "\n\n") + "\n\n", markdown)
    lines = markdown.splitlines()
    found = {number: [line.strip()] for number, line in enumerate(lines)}  # each line is a row until a block takes it
    opener, marks = "", ""  # the token before this one, which opens its block: its type and its markup
    for token in MARKDOWN.parse("\n".join(lines)):
        start, end = token.map or (0, 0)
        if token.type in WHOLE:  # keep its indent, so a comment in code is never read as a heading
            claimed = ["\n".join(lines[start:end]).rstrip()]
        elif token.type == "inline" and marks.startswith("#"):
            claimed = [lines[start].strip()]
        elif token.type == "inline" and opener not in CELL:
            claimed = sentences(token.content)
        else:
            claimed = None
        if claimed is not None:  # the block's rows go on its first line, and its other lines get none
            found |= {number: claimed if number == start else [] for number in range(start, end)}
        opener, marks = token.type, token.markup
    rows = [text for claimed in found.values() for text in claimed]
    return [text for text in rows if any(map(str.isalnum, text))]


def functions(node: ast.AST, within: str = "") -> list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]]:
    """Find each function under a node, with its name, written `Class.name` for a method.

    A function nested inside another counts as part of it.
    """
    found: list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]] = []
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
            found.append((within + child.name, child))
        else:
            found += functions(child, f"{within}{child.name}." if isinstance(child, ast.ClassDef) else within)
    return found


def units(name: str, script: Path) -> list[dict[str, Any]]:
    """List the parts of an old script that its rules have to cover: the whole script, then each function in it."""
    text = script.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(text if script.suffix == ".py" else "")
    except SyntaxError, ValueError:
        tree = ast.parse("")  # Python can't parse it, so it is one part
    whole = {"unit": f"{name}:", "from": 1, "to": max(1, len(text.splitlines()))}
    return [
        whole,
        *({"unit": f"{name}:{part}", "from": node.lineno, "to": node.end_lineno} for part, node in functions(tree)),
    ]


def old_files(old: Path) -> tuple[dict[str, Path], list[str]]:
    """Find the old skill's files to list, by their path in it and in name order, and a line for each group skipped."""
    names = sorted(path.relative_to(old) for path in old.rglob("*", recurse_symlinks=True) if path.is_file())
    skipped = {pattern: [name for name in names if name.full_match(pattern)] for pattern in CONFIG["old_skipped"]}
    files = {name.as_posix(): old / name for name in names if not any(name in each for each in skipped.values())}
    return files, [
        f"left out {len(each)} of the old skill's files, in {pattern}" for pattern, each in skipped.items() if each
    ]


def is_script(name: str, path: Path) -> bool:
    """Return whether a file of the old skill is a script, judging by its path in the skill and its first bytes."""
    runs = path.suffix == ".py" or name.startswith("scripts/") or path.read_bytes().startswith(b"#!")
    return runs and path.suffix != ".md"


def read(path: Path, name: str) -> list[str]:
    """Split a file of words into the texts that each get a row.

    Raises:
        ValueError: It isn't UTF-8 text.

    """
    try:
        return texts(path.read_text("utf-8-sig"))
    except UnicodeDecodeError as error:
        message = f"{name} isn't UTF-8 text"
        raise ValueError(message) from error


def listing(sources: Path, files: dict[str, Path], before: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """List the owner's words, then the old skill's files, then the rules in its scripts, one row per text.

    A row keeps the id it had in `before`, or gets the next new one.
    """
    words = [path for path in sorted(sources.glob("[!.]*")) if path.suffix in WORDS and path.name not in OURS]
    found: list[dict[str, Any]] = [{"source": path.name, "text": text} for path in words for text in read(path, path)]
    for name, path in files.items():
        said = read(path, f"the old skill's {name}") if path.suffix == ".md" else [f"The file {name}"]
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


def misplaced(out: Path) -> str:
    """Find why a folder can't hold a skill, from its name and location; return the message, or an empty string."""
    if not NAME.fullmatch(out.resolve().name):
        return f"{out} isn't named action-object, two lowercase words joined by a hyphen; rename it"
    skills = out.resolve().parent
    if skills.name != "skills" or not (skills.parent / ".claude-plugin" / "plugin.json").is_file():
        return f"{out} isn't in a plugin's skills folder, where its hook is looked up; use <plugin>/skills/<name>"
    return ""


def unfit(sources: Path, out: Path, skill: str, before: list[dict[str, Any]], ruled: dict[str, Any]) -> str:
    """Find why a folder can't be the skill's working folder, from what it contains and where it is.

    Returns the message saying why, or an empty string.
    """
    extra = sorted(path.name for path in sources.glob("[!.]*") if path.suffix not in WORDS and path.name not in OURS)
    if extra:
        return f"{sources} contains {', '.join(extra)}, but it should only contain .md and .txt files; take them out"
    if sources.resolve().is_relative_to(out.resolve()):
        return f"{sources} is inside {out}; keep the sources outside the skill's folder"
    if ruled.get(SKILL, skill) != skill:
        return f"{sources} was used for {ruled[SKILL]}, not {skill}; give each skill a working folder of its own"
    if not before and ruled.keys() - BESIDE:
        return (
            f"{sources / SENTENCES}, which says what each ruling is for, is gone; put it back, or delete {RULINGS} too"
        )
    if any(row["source"].startswith(f"{OLD}:") for row in before) and not (sources / OLD).exists():
        return f"{sources / OLD}, the copy of the old skill, is gone; put it back"
    return ""


def load(path: Path, kind: type) -> Any:  # ruff: ignore[any-type]: a list of rows or the rulings by id
    """Read a JSON file an earlier run left; return an empty `kind` when the file isn't there.

    Raises:
        ValueError: The file doesn't contain valid JSON of that kind.

    """
    if not path.exists():
        return kind()
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        message = f"{path} isn't valid JSON; fix it: {error}"
        raise ValueError(message) from error
    if not isinstance(found, kind):
        message = f"{path} doesn't contain a JSON {'list' if kind is list else 'object'}; fix it"
        raise ValueError(message)  # ruff: ignore[type-check-without-type-error]: a file's fault, not the caller's
    return found


def save(path: Path, value: object) -> None:
    """Write a JSON file for Claude and the next run to read."""
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def list_all(sources: Path, out: Path) -> list[str]:
    """Write the copy of the old skill, the units of its scripts, the rows and their rulings; return the counts.

    Raises:
        ValueError: The listing stops; the message says why.
        OSError: The old skill can't be copied in full.

    """
    if stop := misplaced(out):
        raise ValueError(stop)
    plugin, ignore = out.resolve().parents[1], sources / ".gitignore"
    if sources.resolve().parent == plugin / ".sources" and not ignore.exists():
        sources.mkdir(parents=True, exist_ok=True)
        ignore.write_text("*\n", encoding="utf-8")  # first of all: the owner's words never go in a public repo
    skill = f"{load(plugin / '.claude-plugin' / 'plugin.json', dict).get('name')}:{out.resolve().name}"
    before, ruled = load(sources / SENTENCES, list), load(sources / RULINGS, dict)
    if stop := unfit(sources, out, skill, before, ruled):
        raise ValueError(stop)
    old = sources / OLD
    # a run writes to `out` only after the rows are ruled, so with no rulings yet, a skill there must be the old one
    uncopied = out.is_dir() and not old.exists() and not ruled.keys() - BESIDE
    files, skipped = old_files(out if uncopied else old)
    parts = [unit for name, path in files.items() if is_script(name, path) for unit in units(name, path)]
    rows = listing(sources, files, before)
    if not rows:
        stop = f"{out} has no skill and {sources} has no words; write a .md file there that says what the skill is for"
        raise ValueError(stop)
    rows, rulings = carried(out, rows, before, ruled)
    if uncopied:
        try:
            shutil.copytree(out, old)
        except OSError:
            shutil.rmtree(old, ignore_errors=True)  # otherwise the next run would take a partial copy for a full one
            raise
    settings = {SETTINGS: ruled[SETTINGS]} if SETTINGS in ruled else {}
    save(sources / UNITS, parts)
    save(sources / SENTENCES, rows)
    save(sources / RULINGS, {SKILL: skill} | settings | rulings)
    return [f"{len(rows)} rows in {sources / SENTENCES}, {len(rulings)} already ruled", *skipped]


def main(argv: list[str] | None = None) -> int:
    """List the folders given on the command line into the working folder; return 0 when written, 1 when it stops."""
    parser = argparse.ArgumentParser(description="List a skill's sources and its old skill as rows.")
    parser.add_argument("sources", type=Path, help="the working folder, holding the owner's words in .md or .txt files")
    parser.add_argument("out", type=Path, help="the skill's folder, holding the old skill when there is one")
    args = parser.parse_args(argv)
    try:
        told, code = list_all(args.sources, args.out), 0
    except (OSError, ValueError) as error:
        told, code = [str(error)], 1
    sys.stdout.write("".join(f"list-rules: {line}\n" for line in told))
    return code


if __name__ == "__main__":
    sys.exit(main())
