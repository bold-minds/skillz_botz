#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = []
# ///
"""Record everything the owner says about a piece of work in their exact words, and track what their approvals cover.

Usage (the first line runs it through uv, which fetches the pinned Python):
    words.py add <words.json> <entries.json>
    words.py version <words.json> <path>...
    words.py approve <words.json> --step <step> --where <where> --words <file> --shown <version> <path>...
    words.py approved <words.json> --step <step> <path>...
    words.py notes <words.json> --step <step> [--since <id>]

`<words.json>` is a list, oldest first. An entry is never changed or removed, and every value in it is a string: its
`id` and the time it was saved, `at`, then the fields that were given:
- `where` it was said, and the `step` of the work it is for: any name.
- `kind`: `said`, `comment`, `answer`, `approval`, or `withdrawal`, which takes back the step's approval.
- what it is `about`, and the `version` of that thing; either may be empty.
- `words`: the owner's words, exactly as they came, line endings included.

A version is the sha256 of each path given and of each file's path and contents, in any order. A path is identified by
its location relative to words.json's folder, and a link by what it points to. A version leaves out words.json and the
files this script keeps next to it, open questions (an `open-*.json` that contains `questions`), generated files (those
with a `made-from` stamp), and hidden files in a folder. `version` refuses a path with nothing in it that counts.
`approve` saves an approval only of the version the owner was shown, and saves each file's own hash in
`<words.json>.versions/<id>.json`, so that `approved` can say what changed.

It prints the ids, the version, `Approved: <id>` or the notes, and exits 0; otherwise it prints one line saying what is
wrong, or why it isn't approved, and exits 1. `add` and `approve` create words.json if it doesn't exist.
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

GIVEN = ("where", "step", "kind", "about", "version", "words")  # the fields of an entry to add
NOTES = ("comment", "answer")
SAID = ("said", *NOTES, "withdrawal")  # the kinds `add` accepts; `approve` saves an approval, with what it covers
DECIDES = ("approval", "withdrawal")
# how a generated file starts: make-page's stamp in a page's head, or the first key of a whiteboard.json
MADE = re.compile(rb'\s*(<.*?<meta name="made-from" content=|\{\s*"made-from":\s*)"[0-9a-f]+"', re.DOTALL)
HEAD = 2**16  # bytes, far more than ever comes before a stamp


def read(path: Path, kind: type) -> Any:  # ruff: ignore[any-type]: whatever JSON the file contains
    """Read a file: its exact text when `kind` is str, otherwise its parsed JSON, a list or a dict.

    Raises:
        TypeError: The JSON is a different type.
        ValueError: The file isn't UTF-8 or JSON; the message names the file.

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
    """Read a list of entries, each with exactly these keys, all strings, and one of these kinds.

    Raises:
        ValueError: An entry doesn't match; the message names the file and the entry's position in it.

    """
    entries = read(path, list)
    for number, entry in enumerate(entries, 1):
        if not isinstance(entry, dict) or {key: type(held) for key, held in entry.items()} != dict.fromkeys(keys, str):
            message = f"{path}: entry {number} must have exactly these keys, each a string: {', '.join(keys)}"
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
    """Open words.json to add to it; afterwards it is written in full, or not at all if something went wrong.

    Another command that changes it waits until this one is done. The lock is on the folder, so it leaves no lock file
    behind, and it is released when the process ends.

    Yields:
        The entries so far, or none when there is no words.json.

    """
    folder = os.open(words.parent, os.O_RDONLY)
    try:
        fcntl.flock(folder, fcntl.LOCK_EX)
        entries = load_kept(words) if words.exists() else []
        before = len(entries)
        yield entries
        if len(entries) > before:  # otherwise its modified time stays the same, so nothing built from it looks stale
            part = words.with_name(f".{words.name}.part")
            part.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            part.replace(words)
    finally:
        os.close(folder)


def keep(entries: list[dict[str, str]], given: dict[str, str]) -> str:
    """Add the given entry to the entries, with the next id and the current time; return the id."""
    ids = {entry["id"] for entry in entries}
    new = next(name for number in itertools.count(len(ids) + 1) if (name := f"W{number}") not in ids)
    at = datetime.now().astimezone().isoformat(timespec="seconds")
    entries.append({"id": new, "at": at} | {key: given[key] for key in GIVEN})
    return new


def versions(words: Path) -> Path:
    """Return the folder that contains the files' hashes for each approval."""
    return words.with_name(f"{words.name}.versions")


def place(words: Path, path: Path) -> str:
    """Return a path relative to words.json's folder, however it was written."""
    return os.path.relpath(path.resolve(), words.parent)


def places(words: Path, paths: list[Path]) -> str:
    """Describe what an approval covers, in the same order however the paths were given."""
    return " ".join(sorted({place(words, path) for path in paths}))


def covered(words: Path, path: Path) -> list[Path]:
    """Find each file under a path that a version covers; none when there is nothing there."""
    if path in {words, versions(words)}:
        return []
    if path.resolve() in {each.resolve() for each in path.parents}:  # a link back up, which would loop forever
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
    """Hash each file these paths cover, by relative path; a given path that isn't such a file gets an empty hash."""
    found = {}
    for path in paths:
        found[place(words, path)] = ""
        for file in covered(words, path.resolve()):
            with file.open("rb") as opened:
                found[os.path.relpath(file, words.parent)] = hashlib.file_digest(opened, "sha256").hexdigest()
    return found


def version_of(found: dict[str, str]) -> str:
    """Combine these contents into a single hash."""
    return hashlib.sha256(json.dumps(found, sort_keys=True).encode()).hexdigest()


def decisions(entries: list[dict[str, str]], step: str) -> list[dict[str, str]]:
    """Find a step's approvals and withdrawals; the last one decides."""
    return [entry for entry in entries if entry["kind"] in DECIDES and entry["step"] == step]


def add(args: argparse.Namespace) -> tuple[str, int]:
    """Save each given entry unless it is already there (an answer only as the question's last one); print each id."""
    given = load(args.entries, GIVEN, SAID)
    ids = []
    with changing(args.file) as entries:
        for entry in given:
            alike = [old for old in entries if all(old[key] == entry[key] for key in GIVEN[:-1])]
            if entry["kind"] == "answer":
                alike = alike[-1:]  # an answer that was changed and then changed back is saved again
            if entry["kind"] == "withdrawal":  # and so is a withdrawal after the approval was given again
                alike = [old for old in decisions(entries, entry["step"])[-1:] if old in alike]
            there = [old["id"] for old in alike if old["words"] == entry["words"]]
            ids.append(there[0] if there else keep(entries, entry))
    return "\n".join(ids), 0


def version(args: argparse.Namespace) -> tuple[str, int]:
    """Print the version of the paths as they are now.

    Raises:
        ValueError: A path covers nothing, so an approval of it would stand no matter what happened to it.

    """
    for path in args.paths:
        if not covered(args.file, path.resolve()):
            message = f"{path}: nothing there that an approval can cover"
            raise ValueError(message)
    return version_of(contents(args.file, args.paths)), 0


def approve(args: argparse.Namespace) -> tuple[str, int]:
    """Save an approval of the paths, unless they have changed since the owner was shown them."""
    said = read(args.words, str)
    found = contents(args.file, args.paths)
    if version_of(found) != args.shown:
        return "Changed since shown", 1
    given = {"where": args.where, "step": args.step, "kind": "approval", "about": places(args.file, args.paths)}
    with changing(args.file) as entries:
        new = keep(entries, given | {"version": args.shown, "words": said})
        hashes = versions(args.file) / f"{new}.json"  # written before the approval, so no approval lacks its hashes
        hashes.parent.mkdir(exist_ok=True)
        hashes.write_text(json.dumps(found, indent=2) + "\n", encoding="utf-8")
    return f"Approved: {new}", 0


def approved(args: argparse.Namespace) -> tuple[str, int]:
    """Say whether the step's last approval covers exactly these paths as they are now, and if not, what changed."""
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
    """Print the step's comments and answers as JSON: all of them, or those saved after a given entry.

    Raises:
        ValueError: There is no entry with that id.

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
    """Run the command given on the command line; print its result, or a line saying what is wrong."""
    parser = argparse.ArgumentParser(prog="words", description="Keep the owner's exact words and approvals.")
    commands = parser.add_subparsers(required=True)
    for run in (add, version, approve, approved, notes):
        command = commands.add_parser(run.__name__, description=run.__doc__.partition("\n")[0])
        command.set_defaults(run=run)
        command.add_argument("file", metavar="words.json", type=Path, help="the file that contains the owner's words")
        if run in {approve, approved, notes}:
            command.add_argument("--step", required=True, help="the name of the step of the work")
        if run in {version, approve, approved}:
            command.add_argument("paths", metavar="path", nargs="+", type=Path, help="a file or a folder")
        if run is add:
            command.add_argument("entries", metavar="entries.json", type=Path, help=f"a list of: {', '.join(GIVEN)}")
        if run is approve:
            command.add_argument("--where", required=True, help="where the owner said it, such as chat")
            command.add_argument("--words", required=True, type=Path, help="the file that contains what they said")
            command.add_argument("--shown", required=True, help="the version they were shown")
        if run is notes:
            command.add_argument("--since", metavar="id", help="only entries saved after this one")
    args = parser.parse_args(argv)
    args.file = args.file.resolve()
    try:
        line, code = args.run(args)
    except OSError as error:
        line, code = f"words: {error.filename or args.file}: {error.strerror}", 1
    except (TypeError, ValueError) as error:
        line, code = f"words: {error}", 1
    sys.stdout.write(f"{line}\n".encode(errors="backslashreplace").decode())  # a file name might not be valid UTF-8
    return code


if __name__ == "__main__":
    sys.exit(main())
