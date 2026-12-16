#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = []
# ///
"""Keep everything the owner says about a piece of work in their exact words, and know what their approvals cover.

Usage (the first line runs it through uv, which fetches the pinned Python):
    words.py add <words.json> <entries.json>
    words.py version <words.json> <path>...
    words.py approve <words.json> --step <step> --where <where> --words <file> --shown <version> <path>...
    words.py approved <words.json> --step <step> <path>...
    words.py notes <words.json> --step <step> [--since <id>]

`<words.json>` is a list, oldest first. An entry is never changed or removed, and all in it is text: its `id` and the
time it was kept, `at`, then what was given:
- `where` it was said, and the `step` of the work it is for: any name.
- `kind`: `said`, `comment`, `answer`, `approval`, or `withdrawal`, which takes the step's approval back.
- what it is `about`, and the `version` of that; each may be empty.
- `words`: the owner's, exactly as they came, line endings and all.

A version is the sha256 of each path given and of each file's path and contents, whatever the order. A path is known by
its place from words.json's folder, and a link by what it leads to. Left out are words.json and what this keeps beside
it, open questions (an `open-*.json` that holds `questions`), what is generated (it has a `made-from` stamp), and the
hidden files in a folder. `version` refuses a path with nothing else in it. `approve` keeps an approval only of the
version the owner was shown, and each file's own hash in `<words.json>.versions/<id>.json`, so that `approved` can name
what changed.

Prints the ids, the version, `Approved: <id>` or the notes, and exits 0; else prints one line saying what is wrong, or
why it isn't approved, and exits 1. `add` and `approve` make words.json when it isn't there.
"""

import argparse
import contextlib
import fcntl
import hashlib
import itertools
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Generator

GIVEN = ("where", "step", "kind", "about", "version", "words")  # what an entry to add holds
NOTES = ("comment", "answer")
SAID = ("said", *NOTES, "withdrawal")  # the kinds `add` takes: an approval is kept by `approve`, with what it covers
DECIDES = ("approval", "withdrawal")
# how a generated file starts: make-page's stamp in a page's head, or the first key of a whiteboard.json
MADE = re.compile(rb'\s*(<.*?<meta name="made-from" content=|\{\s*"made-from":\s*)"[0-9a-f]+"', re.DOTALL)
HEAD = 2**16  # bytes, far more than comes before a stamp


def read(path: Path, kind: type) -> Any:  # ruff: ignore[any-type]: whatever JSON the file holds
    """Read a file: its text exactly as it is when `kind` is str, else its JSON, a list or a dict.

    Raises:
        TypeError: The JSON is another kind.
        ValueError: It isn't UTF-8 or JSON; names the file.

    """
    try:
        text = path.read_bytes().decode()
        held = text if kind is str else json.loads(text)
    except ValueError as error:
        message = f"{path}: {error}"
        raise ValueError(message) from error
    if not isinstance(held, kind):
        message = f"{path}: isn't a JSON {'list' if kind is list else 'object'}"
        raise TypeError(message)
    return held


def load(path: Path, keys: tuple[str, ...], kinds: tuple[str, ...]) -> list[dict[str, str]]:
    """Read a list of entries, each with exactly these keys, all text, and one of these kinds.

    Raises:
        ValueError: An entry is anything else; names the file and the entry's place in it.

    """
    entries = read(path, list)
    for number, entry in enumerate(entries, 1):
        if not isinstance(entry, dict) or {key: type(held) for key, held in entry.items()} != dict.fromkeys(keys, str):
            message = f"{path}: entry {number} must hold {', '.join(keys)}, each a text, and nothing else"
            raise ValueError(message)
        if entry["kind"] not in kinds:
            message = f"{path}: entry {number}: the kind {entry['kind']!r} isn't one of {', '.join(kinds)}"
            raise ValueError(message)
    return entries


def load_kept(words: Path) -> list[dict[str, str]]:
    """Read words.json."""
    return load(words, ("id", "at", *GIVEN), (*SAID, "approval"))


@contextlib.contextmanager
def changing(words: Path) -> Generator[list[dict[str, str]]]:
    """Open words.json to add to it; it is then written whole, or not at all when something went wrong.

    Another command that changes it waits until this one is done: the lock is on the folder, so it leaves no file, and
    ends with the process.

    Yields:
        The entries so far, none when there is no words.json.

    """
    folder = os.open(words.parent, os.O_RDONLY)
    try:
        fcntl.flock(folder, fcntl.LOCK_EX)
        entries = load_kept(words) if words.exists() else []
        before = len(entries)
        yield entries
        if len(entries) > before:  # else its time stays too, so nothing made from it looks out of date
            part = words.with_name(f".{words.name}.part")
            part.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            part.replace(words)
    finally:
        os.close(folder)


def keep(entries: list[dict[str, str]], given: dict[str, str]) -> str:
    """Add what was given to the entries, with the next id and the time; gives the id."""
    ids = {entry["id"] for entry in entries}
    new = next(name for number in itertools.count(len(ids) + 1) if (name := f"W{number}") not in ids)
    at = datetime.now().astimezone().isoformat(timespec="seconds")
    entries.append({"id": new, "at": at} | {key: given[key] for key in GIVEN})
    return new


def versions(words: Path) -> Path:
    """Name the folder of the files' hashes at each approval."""
    return words.with_name(f"{words.name}.versions")


def place(words: Path, path: Path) -> str:
    """Name a path by its place from words.json's folder, however it was written."""
    return os.path.relpath(path.resolve(), words.parent)


def places(words: Path, paths: list[Path]) -> str:
    """Name what an approval is of, in one order however the paths were given."""
    return " ".join(sorted({place(words, path) for path in paths}))


def covered(words: Path, path: Path) -> list[Path]:
    """Find each file at a path that a version covers; none when nothing is there."""
    if path in {words, versions(words)}:
        return []
    if path.resolve() in {each.resolve() for each in path.parents}:  # a link back up, which would never end
        return []
    if path.is_dir():
        return [file for each in path.iterdir() if not each.name.startswith(".") for file in covered(words, each)]
    if not path.is_file():
        return []
    with path.open("rb") as file:
        head = file.read(HEAD)
    asks = path.match("open-*.json") and b'"questions"' in head
    return [] if asks or MADE.match(head) else [path]


def contents(words: Path, paths: list[Path]) -> dict[str, str]:
    """Hash each file these paths cover, by its place; a path given that isn't such a file has an empty hash."""
    found = {}
    for path in paths:
        found[place(words, path)] = ""
        for file in covered(words, path.resolve()):
            with file.open("rb") as opened:
                found[os.path.relpath(file, words.parent)] = hashlib.file_digest(opened, "sha256").hexdigest()
    return found


def version_of(found: dict[str, str]) -> str:
    """Name these contents by one hash."""
    return hashlib.sha256(json.dumps(found, sort_keys=True).encode()).hexdigest()


def decisions(entries: list[dict[str, str]], step: str) -> list[dict[str, str]]:
    """Find a step's approvals and withdrawals, the last of which decides."""
    return [entry for entry in entries if entry["kind"] in DECIDES and entry["step"] == step]


def add(args: argparse.Namespace) -> tuple[str, int]:
    """Keep each entry given, unless it is there already, an answer as the question's last one; prints each one's id."""
    given = load(args.entries, GIVEN, SAID)
    ids = []
    with changing(args.file) as entries:
        for entry in given:
            alike = [old for old in entries if all(old[key] == entry[key] for key in GIVEN[:-1])]
            if entry["kind"] == "answer":
                alike = alike[-1:]  # an answer changed, then changed back, is the last one again
            if entry["kind"] == "withdrawal":  # and so is one of an approval given again
                alike = [old for old in decisions(entries, entry["step"])[-1:] if old in alike]
            there = [old["id"] for old in alike if old["words"] == entry["words"]]
            ids.append(there[0] if there else keep(entries, entry))
    return "\n".join(ids), 0


def version(args: argparse.Namespace) -> tuple[str, int]:
    """Print the version of the paths as they are now.

    Raises:
        ValueError: A path covers nothing, so an approval of it would stand whatever happened to it.

    """
    for path in args.paths:
        if not covered(args.file, path.resolve()):
            message = f"{path}: nothing there that an approval can cover"
            raise ValueError(message)
    return version_of(contents(args.file, args.paths)), 0


def approve(args: argparse.Namespace) -> tuple[str, int]:
    """Keep an approval of the paths, unless they are no longer what the owner was shown."""
    said = read(args.words, str)
    found = contents(args.file, args.paths)
    if version_of(found) != args.shown:
        return "Changed since shown", 1
    given = {"where": args.where, "step": args.step, "kind": "approval", "about": places(args.file, args.paths)}
    with changing(args.file) as entries:
        new = keep(entries, given | {"version": args.shown, "words": said})
        hashes = versions(args.file) / f"{new}.json"  # written before the approval is, so none stands without them
        hashes.parent.mkdir(exist_ok=True)
        hashes.write_text(json.dumps(found, indent=2) + "\n", encoding="utf-8")
    return f"Approved: {new}", 0


def approved(args: argparse.Namespace) -> tuple[str, int]:
    """Say whether the step's last approval is of exactly these paths as they are now, and if not, what changed."""
    entries = load_kept(args.file) if args.file.exists() else []
    decided = decisions(entries, args.step)
    if not decided:
        return "Not approved: never", 1
    last, now = decided[-1], contents(args.file, args.paths)
    if last["kind"] == "withdrawal":
        return f"Not approved: taken back in {last['id']}", 1
    if version_of(now) == last["version"]:
        return f"Approved: {last['id']}", 0
    if places(args.file, args.paths) != last["about"]:
        return f"Not approved: {last['id']} is of {last['about']}", 1
    then = read(versions(args.file) / f"{last['id']}.json", dict)
    changed = [name for name in sorted(then | now) if then.get(name) != now.get(name)]
    return f"Not approved: changed since {last['id']}: {', '.join(changed)}", 1


def notes(args: argparse.Namespace) -> tuple[str, int]:
    """Print the step's comments and answers as JSON: all of them, or those kept after one entry.

    Raises:
        ValueError: There is no entry of that id.

    """
    entries = load_kept(args.file)
    ids = [entry["id"] for entry in entries]
    if args.since and args.since not in ids:
        message = f"{args.file}: has no entry {args.since}"
        raise ValueError(message)
    later = entries[ids.index(args.since) + 1 :] if args.since else entries
    asked = [entry for entry in later if entry["step"] == args.step and entry["kind"] in NOTES]
    return json.dumps(asked, indent=2, ensure_ascii=False), 0


def main(argv: list[str] | None = None) -> int:
    """Run the command named on the command line; prints what it gives, or the line that says what is wrong."""
    parser = argparse.ArgumentParser(prog="words", description="Keep the owner's exact words and approvals.")
    commands = parser.add_subparsers(required=True)
    for run in (add, version, approve, approved, notes):
        command = commands.add_parser(run.__name__, description=run.__doc__.partition("\n")[0])
        command.set_defaults(run=run)
        command.add_argument("file", metavar="words.json", type=Path, help="the file that holds the owner's words")
        if run in {approve, approved, notes}:
            command.add_argument("--step", required=True, help="the step of the work, by its name")
        if run in {version, approve, approved}:
            command.add_argument("paths", metavar="path", nargs="+", type=Path, help="a file or a folder")
        if run is add:
            command.add_argument("entries", metavar="entries.json", type=Path, help=f"a list: {', '.join(GIVEN)}")
        if run is approve:
            command.add_argument("--where", required=True, help="where the owner said it, such as chat")
            command.add_argument("--words", required=True, type=Path, help="the file that holds what they said")
            command.add_argument("--shown", required=True, help="the version they were shown")
        if run is notes:
            command.add_argument("--since", metavar="id", help="only what was kept after this entry")
    args = parser.parse_args(argv)
    args.file = args.file.resolve()
    try:
        line, code = args.run(args)
    except OSError as error:
        line, code = f"words: {error.filename or args.file}: {error.strerror}", 1
    except (TypeError, ValueError) as error:
        line, code = f"words: {error}", 1
    sys.stdout.write(f"{line}\n".encode(errors="backslashreplace").decode())  # a file's name may not be UTF-8
    return code


if __name__ == "__main__":
    sys.exit(main())
