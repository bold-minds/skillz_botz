#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["markdown-it-py==4.3.0"]
# ///
"""List a skill's sources and its old skill as rows, so each gets a ruling.

Usage (the first line runs it through uv, which fetches the pinned Python and markdown-it-py):
    list_rules.py <sources> <out>

<sources> is write-skill's working folder for one skill, made when it isn't there: the owner's words, in any .md or .txt
file at its top, and what each run leaves. <out> is the skill's folder. When the first run finds a skill in it, it
copies it to <sources>/old, and every run lists the old skill from there. In <plugin>/.sources, the working folder gets
a .gitignore that keeps it out of git, before anything else is done.

Writes <sources>/sentences.json, a list of rows `{"id", "source", "text"}`, and prints the count. A row's source is
its file, an old skill's after `old:`. The old skill's files that config/sort.json skips are left out, and counted.

A file of the owner's words, or a .md file of the old skill, gives a row for each sentence of its prose and of its
frontmatter's lines, for each `#` heading and code block as written, and for each other line that holds a letter or a
digit, such as a table's. A sentence ends at a word that ends in `.`, `!` or `?`, unless the word is one of
config/sort.json's abbreviations. The frontmatter's `hooks:` give no row: every skill gets its hook anew.

Any other file of the old skill gives one row, naming it. A script, which is a .py file, one that starts `#!`, or any
other file in `scripts/`, also gives a row for each of its rules in <sources>/old-rules.json, which work-scripts.md has
Claude write; the row has the rule's `line` and `reads` too, and its source is `old:<unit>`. Each part of a script that
file has to cover is a unit, written to <sources>/old-units.json as `{"unit", "from", "to"}`: `<file>:` for the whole,
and `<file>:<function>` or `<file>:<Class>.<method>` for each one a .py file holds.

A row listed on an earlier run keeps its id, and <sources>/rulings.json keeps its ruling, beside its `settings` and the
`skill` the folder is for. A row that is no longer there goes, unless the skill still says it, where its ruling's
`line` or `rule` names and no kept row's does: then it stays, ruled `drop`, until that is taken out.

Stops, writing nothing, when <sources> holds a file that is neither words nor a run's, sits inside <out>, was used for
another skill, never saw the skill in <out>, or has rulings but no rows; when <out> isn't named action-object or isn't
in a plugin's skills folder; when there is no row to list; when a file of words isn't UTF-8 text; or when a run's JSON
file can't be read.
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
SKILL, SETTINGS = "skill", "settings"  # beside the rulings: whose they are, and the model and effort it runs on
GONE = "its words were taken out"  # why a row the skill still says is dropped
WHERE = ("line", "rule")  # in a ruling, what the skill says its row with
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
        if token.type in WHOLE:  # keeps its indent, so a comment in code never reads as a heading
            claimed = ["\n".join(lines[start:end]).rstrip()]
        elif token.type == "inline" and marks.startswith("#"):
            claimed = [lines[start].strip()]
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
    whole = {"unit": f"{name}:", "from": 1, "to": max(1, len(text.splitlines()))}
    return [
        whole,
        *({"unit": f"{name}:{part}", "from": node.lineno, "to": node.end_lineno} for part, node in functions(tree)),
    ]


def old_files(old: Path) -> tuple[dict[str, Path], list[str]]:
    """Find the old skill's files to list, each by its path in it, in name order; and a line for those skipped."""
    names = sorted(path.relative_to(old) for path in old.rglob("*") if path.is_file())
    skipped = {pattern: [name for name in names if name.full_match(pattern)] for pattern in CONFIG["old_skipped"]}
    files = {name.as_posix(): old / name for name in names if not any(name in each for each in skipped.values())}
    return files, [
        f"left out {len(each)} files in the old skill's {pattern}" for pattern, each in skipped.items() if each
    ]


def is_script(name: str, path: Path) -> bool:
    """Tell whether a file of the old skill is a script, by its path in the skill and its first bytes."""
    runs = path.suffix == ".py" or name.startswith("scripts/") or path.read_bytes().startswith(b"#!")
    return runs and path.suffix != ".md"


def read(path: Path, name: str) -> list[str]:
    """Cut a file of words into the texts that each get a row.

    Raises:
        ValueError: It isn't UTF-8 text.

    """
    try:
        return texts(path.read_text("utf-8-sig"))
    except UnicodeDecodeError as error:
        message = f"{name} isn't UTF-8 text"
        raise ValueError(message) from error


def listing(sources: Path, files: dict[str, Path], before: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """List the owner's words, then the old skill's files, then its scripts' rules, a row per text.

    A row's id is the one it had in `before`, or the next new one.
    """
    words = [path for path in sorted(sources.glob("[!.]*")) if path.suffix in WORDS and path.name != DROPPED]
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


def unknown(sources: Path, out: Path, skill: str, before: list[dict[str, Any]], ruled: dict[str, Any]) -> str:
    """Find why a working folder isn't this skill's, from its rows and rulings: the line saying so, or nothing."""
    if ruled.get(SKILL, skill) != skill:
        return f"{sources} was used for {ruled[SKILL]}, not {skill}; give each skill a working folder of its own"
    if not before and ruled.keys() - {SKILL, SETTINGS}:
        return (
            f"{sources / SENTENCES}, which says what each ruling is for, is gone; put it back, or delete {RULINGS} too"
        )
    if not before or (sources / OLD).exists():
        return ""
    if any(row["source"].startswith(f"{OLD}:") for row in before):
        return f"{sources / OLD}, the copy of the old skill, is gone; put it back"
    if (out / "SKILL.md").exists() and not any(map(places, ruled.values())):
        return (
            f"{out} holds a skill {sources} neither copied nor wrote; use another folder or, if a run died while"
            f" writing it, delete {out / 'SKILL.md'} and run again"
        )
    return ""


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


def load(path: Path, kind: type) -> Any:  # ruff: ignore[any-type]: a list of rows or the rulings by id
    """Read a JSON file an earlier run left; an empty `kind` when it isn't there.

    Raises:
        ValueError: It doesn't hold one.

    """
    if not path.exists():
        return kind()
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        message = f"{path} isn't JSON; mend it: {error}"
        raise ValueError(message) from error
    if not isinstance(found, kind):
        message = f"{path} doesn't hold a JSON {'list' if kind is list else 'object'}; mend it"
        raise ValueError(message)  # ruff: ignore[type-check-without-type-error]: a file's fault, not the caller's
    return found


def save(path: Path, value: object) -> None:
    """Write a JSON file for Claude and the next run to read."""
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def carried(
    out: Path, rows: list[dict[str, Any]], before: list[dict[str, Any]], ruled: dict[str, Any]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Add to the rows each one that is gone though the skill still says it, ruled `drop`; gives them and the rulings.

    A row whose words were taken out and came back is ruled anew, so it has none. A row that shares its line or rule
    with one that went since the last run loses its own, so that place is written again without the other's words.
    """
    ids = {row["id"] for row in rows}
    drop = {"goes_to": "drop", "reason": GONE, "question": "The skill still said it. Pick: take it out"}
    back = {row for row, ruling in ruled.items() if isinstance(ruling, dict) and ruling.get("reason") == GONE}
    gone = {
        row["id"]: ruled[row["id"]] | drop for row in before if row["id"] not in ids and places(ruled.get(row["id"]))
    }
    shared = {place for row, ruling in gone.items() if row not in back for place in places(ruling)}
    stand = {
        row: {name: value for name, value in ruling.items() if name not in WHERE} if places(ruling) & shared else ruling
        for row, ruling in ruled.items()
        if row in ids - back
    }
    said = still_said(out, stand | gone)
    return (
        [*rows, *(row for row in before if row["id"] in gone.keys() & said)],
        stand | {row: ruling for row, ruling in gone.items() if row in said},
    )


def list_all(sources: Path, out: Path) -> list[str]:
    """Write the old skill's copy, its scripts' units, the rows and their rulings; gives the lines saying how many.

    Raises:
        ValueError: The listing stops, and why; nothing is written.

    """
    plugin, ignore = out.resolve().parent.parent, sources / ".gitignore"
    if sources.resolve().parent == plugin / ".sources" and plugin.is_dir() and not ignore.exists():
        sources.mkdir(parents=True, exist_ok=True)
        ignore.write_text("*\n", encoding="utf-8")  # first of all: the owner's words never go in a public repo
    if stop := misplaced(sources, out):
        raise ValueError(stop)
    skill = f"{load(plugin / '.claude-plugin' / 'plugin.json', dict).get('name')}:{out.resolve().name}"
    before, ruled = load(sources / SENTENCES, list), load(sources / RULINGS, dict)
    if stop := unknown(sources, out, skill, before, ruled):
        raise ValueError(stop)
    old, copy = sources / OLD, sources / ".old"  # the copy's name until it is whole
    shutil.rmtree(copy, ignore_errors=True)
    try:
        if not before and not old.exists() and out.is_dir():
            old = shutil.copytree(out, copy)
        files, skipped = old_files(old)
        parts = [unit for name, path in files.items() if is_script(name, path) for unit in units(name, path)]
        rows = listing(sources, files, before)
        if not rows:
            stop = f"{out} holds no skill and {sources} no words; say there, in a .md file, what the skill is for"
            raise ValueError(stop)
        if copy.exists():
            copy.rename(sources / OLD)
    finally:
        shutil.rmtree(copy, ignore_errors=True)
    rows, rulings = carried(out, rows, before, ruled)
    settings = {SETTINGS: ruled[SETTINGS]} if SETTINGS in ruled else {}
    sources.mkdir(parents=True, exist_ok=True)
    save(sources / UNITS, parts)
    save(sources / SENTENCES, rows)
    save(sources / RULINGS, {SKILL: skill} | settings | rulings)
    return [f"{len(rows)} rows in {sources / SENTENCES}, {len(rulings)} already ruled", *skipped]


def main(argv: list[str] | None = None) -> int:
    """List the folders named on the command line into the working folder; 0 when written, 1 when it stops."""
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
