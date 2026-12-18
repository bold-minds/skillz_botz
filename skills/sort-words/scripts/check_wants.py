#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["jsonschema==4.26.0", "skill-check @ git+https://github.com/bold-minds/skillz_botz@0c926ec54ec7a42676c9a7aed18299c0e35198a2#subdirectory=skill_check"]
# ///
"""Check the reply of sort-words and the files it writes, as the skill's `## Out` says it."""

import json
import re
import sys
from pathlib import Path
from typing import Any

import jsonschema
import skill_check

type Broken = list[tuple[str, object]]

HERE = Path(__file__).resolve().parents[1]
SORTED_KINDS = ("said", "comment", "answer")
LISTS = {"wants": "want", "ruled_out": "thing", "replaced": "was"}
WRITTEN = [["wants.json", "sorted.json"], ["sorted.json"]]  # anything sorted moves `through`
WROTE = re.compile(r"Wrote: \S.*")
NOTHING_NEW = re.compile(r"Nothing new since (W\d+)\.")
QUESTION = re.compile(r"Q(\d+): (.+) Pick: (\S.*)")


def read(path: Path) -> Any:  # ruff: ignore[any-type]: whatever JSON the file holds
    """Read a JSON file; none when it can't be read."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None


def fits(name: str, held: Any) -> bool:  # ruff: ignore[any-type]: whatever JSON the file holds
    """Tell whether JSON fits the schema `<name>.schema.json`."""
    try:
        jsonschema.validate(held, read(HERE / f"{name}.schema.json"))
    except jsonschema.ValidationError:
        return False
    return True


def reply_form(output: list[str], asks: list[str]) -> Broken:
    """Find what is wrong with which of the three replies this is."""
    missing = [line for line in asks if line.startswith("Missing:")]
    wrote = bool(output) and all(WROTE.fullmatch(line) for line in output)
    new = len(output) == 1 and bool(NOTHING_NEW.fullmatch(output[0]))
    right = (not output and asks and len(missing) in {0, len(asks)}) or (wrote and not missing) or (new and not asks)
    return [] if right else [("reply-form", "reply")]


def wrote_lines(output: list[str], out: Path) -> Broken:
    """Find what is wrong with the `Wrote:` lines, by the files and by what `.wants.json` held."""
    lines = [line for line in output if WROTE.fullmatch(line)]
    if not lines:
        return []
    named = [Path(line.removeprefix("Wrote: ")).resolve() for line in lines]
    names = [path.name if path.parent == out.resolve() else str(path) for path in named]
    old = read(out / ".wants.json")
    changed = old != read(out / "wants.json")  # with no .wants.json, the file is new
    right = names in WRITTEN and ("wants.json" in names) == changed
    return [] if right else [("wrote-lines", lines[0])]


def files_there(output: list[str]) -> Broken:
    """Find a file a `Wrote:` line names that isn't there, or can't be read as JSON."""
    named = [Path(line.removeprefix("Wrote: ")) for line in output if WROTE.fullmatch(line)]
    return [("files-there", path) for path in named if read(path) is None]


def entries(words: Path) -> list[dict[str, str]] | None:
    """Read words.json; none when it isn't a list of entries, each with an id, a kind and words, all of them text."""
    held = read(words)
    keys = ("id", "kind", "words")
    ok = isinstance(held, list) and all(
        isinstance(each, dict) and all(isinstance(each.get(key), str) for key in keys) for each in held
    )
    return held if ok else None


def standing(wants: dict[str, Any]) -> list[dict[str, Any]]:
    """List the items that stand: the wants and what is ruled out."""
    return [*wants["wants"], *wants["ruled_out"]]


def placed(wants: dict[str, Any], sorted_: dict[str, Any]) -> set[str]:
    """Give the ids of the entries the two files place."""
    items = [item for name in LISTS for item in wants[name]]
    return {item["word"] for item in items} | set(sorted_["nothing"]) | set(sorted_["asked"])


def placing(wants: dict[str, Any], sorted_: dict[str, Any], held: list[dict[str, str]]) -> Broken:
    """Find what is wrong with where each entry is placed: `through`, the entries up to it, and the kinds left out."""
    found: Broken = []
    ids = [each["id"] for each in held]
    kinds = {each["id"]: each["kind"] for each in held}
    last = next((each["id"] for each in reversed(held) if each["kind"] in SORTED_KINDS), None)
    if sorted_["through"] != last:
        found.append(("through-last", sorted_["through"]))
    upto = ids[: ids.index(sorted_["through"]) + 1] if sorted_["through"] in ids else []
    here = placed(wants, sorted_)
    wanted = {name for name in upto if kinds[name] in SORTED_KINDS}
    if not wanted <= here or here - set(upto):
        found.append(("all-placed", sorted(wanted ^ here)))
    if any(kinds.get(name) not in {None, *SORTED_KINDS} for name in here):
        found.append(("left-out", "words"))
    return found


def quotes(wants: dict[str, Any], held: list[dict[str, str]]) -> Broken:
    """Find a quote that isn't in the words of the entry its `word` names."""
    said = {each["id"]: each["words"] for each in held}
    items = [item for name in LISTS for item in wants[name]]
    return [("quotes-exact", item["word"]) for item in items if item["quote"] not in said.get(item["word"], "")]


def replacing(wants: dict[str, Any], held: list[dict[str, str]]) -> Broken:
    """Find what is wrong with the `by` of each replaced item."""
    found: Broken = []
    ids = [each["id"] for each in held]
    stands = standing(wants)
    for item in wants["replaced"]:
        word, by = item["word"], item["by"]
        later = word in ids and by in ids and ids.index(by) >= ids.index(word)
        chose = by != word or any(each["word"] == by and each["quote"] != item["quote"] for each in stands)
        if not (later and chose):
            found.append(("by-order", by))
        if by not in {each["word"] for each in stands}:
            found.append(("by-stands", by))
    return found


def replaced_gone(wants: dict[str, Any]) -> Broken:
    """Find a replaced item that also stands, with the same `word` and its `was` as the `want` or `thing`."""
    texts = {(each["word"], each.get("want") or each["thing"]) for each in standing(wants)}
    return [("replaced-gone", item["word"]) for item in wants["replaced"] if (item["word"], item["was"]) in texts]


def holds(text: str, term: str) -> bool:
    """Tell whether a text contains a term as a whole word or phrase.

    A term written in lower case matches in any case. A term with a capital letter, such as an app's name,
    matches only as it is written, so "LINE" doesn't match the everyday word "line".
    """
    flags = 0 if term != term.lower() else re.IGNORECASE
    return bool(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text, flags))


def terms_absent(wants: dict[str, Any]) -> Broken:
    """Find a want that contains a term."""
    terms = {term for each in wants["ruled_out"] for term in each["terms"]}
    return [
        ("terms-absent", want["word"]) for want in wants["wants"] if any(holds(want["want"], term) for term in terms)
    ]


LEFT_OUT = re.compile(r"\b(left out|leave \w+(?: \w+)? out|out for now|not wanted|no longer wanted)\b", re.IGNORECASE)


def plain_no_ruled_out(wants: dict[str, Any]) -> Broken:
    """Find a want that only says something is left out: a plain no belongs in `ruled_out`."""
    return [("no-in-ruled-out", want["word"]) for want in wants["wants"] if LEFT_OUT.search(want["want"])]


NEGATED = re.compile(r"\b(?:no|not|without|never)\b(?:\W+\w+){0,3}\W*$", re.IGNORECASE)


def uses(text: str, term: str) -> bool:
    """Tell whether a text uses a term other than to say no to it, as in "no lead-by-lead summary"."""
    flags = 0 if term != term.lower() else re.IGNORECASE
    found = re.finditer(rf"(?<!\w){re.escape(term)}(?!\w)", text, flags)
    return any(not NEGATED.search(text[: each.start()]) for each in found)


def terms_stand(wants: dict[str, Any], held: list[dict[str, str]]) -> Broken:
    """Find a term used by the owner's standing words that came after they said no to it.

    Those words are an entry a want comes from, later than the no and not itself a no. Earlier words that mention
    the thing are fine: the later no replaced them.
    """
    texts = {each["id"]: f"{each.get('about', '')} {each['words']}" for each in held}
    place = {each["id"]: number for number, each in enumerate(held)}
    refusing = {item["word"] for item in wants["ruled_out"]}
    sources = sorted({want["word"] for want in wants["wants"]} - refusing)
    return [
        ("terms-stand", term)
        for item in wants["ruled_out"]
        for term in item["terms"]
        if any(
            place.get(name, -1) > place.get(item["word"], len(held)) and uses(texts.get(name, ""), term)
            for name in sources
        )
    ]


SENTENCE = re.compile(r"[.!?](?:\s|$)")
LONG_ABOUT = 8  # sentences in the `about` of a short yes before it is read as a list of things agreed to
SHORT_YES = 3  # words at most in a reply that only agrees, such as "yes" or "looks good"
FEW_WANTS = 3  # a yes to something that long that gives fewer wants than this has lumped them together


def approvals_split(wants: dict[str, Any], held: list[dict[str, str]]) -> Broken:
    """Find a short yes to something long, such as a whole page, that gave only one want."""
    counts: dict[str, int] = {}
    for want in wants["wants"]:
        counts[want["word"]] = counts.get(want["word"], 0) + 1
    long_yes = [
        each["id"]
        for each in held
        if len(each["words"].split()) <= SHORT_YES and len(SENTENCE.findall(each.get("about", ""))) >= LONG_ABOUT
    ]
    return [("long-yes-split", name) for name in long_yes if 0 < counts.get(name, 0) < FEW_WANTS]


def is_longer(old: list[str], new: list[str]) -> bool:
    """Tell whether the terms are as they were, but for some that grew into longer names that hold them."""
    holds_ = [[holds(other, term) for other in new] for term in old]
    return all(map(any, holds_)) and all(map(any, zip(*holds_, strict=True))) if old else not new


def same_item(name: str, before: dict[str, Any], now: dict[str, Any]) -> bool:
    """Tell whether an item is as it was: `terms` may only be longer, and a replaced item's `by` may change."""
    if name == "ruled_out":
        return is_longer(before["terms"], now["terms"]) and {**before, "terms": 0} == {**now, "terms": 0}
    if name == "replaced":
        return {**before, "by": 0} == {**now, "by": 0}
    return before == now


def earlier_kept(wants: dict[str, Any], old: Any) -> Broken:  # ruff: ignore[any-type]: whatever JSON the file holds
    """Find an item of `.wants.json` that is neither as it was, where it was, nor moved into `replaced`."""
    if not fits("wants", old):
        return [("earlier-kept", ".wants.json")]
    moved = {(item["word"], item["was"]) for item in wants["replaced"]}
    return [
        ("earlier-kept", item["word"])
        for name, key in LISTS.items()
        for item in old[name]
        if not any(same_item(name, item, now) for now in wants[name]) and (item["word"], item[key]) not in moved
    ]


def asking(asks: list[str], out: Path, sorted_: dict[str, Any]) -> Broken:
    """Find what is wrong with open-wants.json: that it holds the reply's questions, and is there when `asked` is."""
    path = out / "open-wants.json"
    questions = [match.groups() for line in asks if (match := QUESTION.fullmatch(line))]
    found: Broken = [("asked-open", "asked")] if bool(sorted_["asked"]) != path.exists() else []
    if not questions:
        return [*found, ("open-form", path)] if path.exists() else found
    held = read(path)
    right = fits("open-wants", held) and [(f"Q{n}", text, pick) for n, text, pick in questions] == [
        (each["id"], each["question"], each["pick"]) for each in held["questions"]
    ]
    return found if right else [*found, ("open-form", path)]


def nothing_alone(wants: dict[str, Any], sorted_: dict[str, Any]) -> Broken:
    """Find an entry in `nothing` that is also placed elsewhere."""
    elsewhere = placed(wants, {**sorted_, "nothing": []})
    return [("nothing-alone", name) for name in sorted_["nothing"] if name in elsewhere]


def nothing_new(output: list[str], sorted_: dict[str, Any]) -> Broken:
    """Find a `Nothing new since` line whose id isn't `through`."""
    ids = [(line, match[1]) for line in output if (match := NOTHING_NEW.fullmatch(line))]
    return [("nothing-new-id", line) for line, name in ids if name != sorted_["through"]]


def sorting(output: list[str], asks: list[str], inputs: dict[str, str]) -> Broken:
    """Find what is wrong with the files, as far as the inputs given let it be seen."""
    out = Path(inputs["out"])
    found = files_there(output) + wrote_lines(output, out)
    wants, sorted_ = read(out / "wants.json"), read(out / "sorted.json")
    good = {"wants": fits("wants", wants), "sorted": fits("sorted", sorted_)}
    found += [(f"{name}-form", out / f"{name}.json") for name, fine in good.items() if not fine]
    if not all(good.values()):
        return found
    found += asking(asks, out, sorted_) + nothing_alone(wants, sorted_)
    found += replaced_gone(wants) + terms_absent(wants) + plain_no_ruled_out(wants) + nothing_new(output, sorted_)
    if (out / ".wants.json").exists():
        found += earlier_kept(wants, read(out / ".wants.json"))
    if "words" not in inputs:
        return found
    held = entries(Path(inputs["words"]))
    if held is None:
        return [*found, ("words-read", inputs["words"])]
    found += placing(wants, sorted_, held) + quotes(wants, held) + replacing(wants, held)
    return found + terms_stand(wants, held) + approvals_split(wants, held)


def broken(output: list[str], asks: list[str], inputs: dict[str, str]) -> Broken:
    """Find each rule the reply breaks: its id, and where."""
    found = reply_form(output, asks)
    if "out" not in inputs or any(line.startswith("Missing:") for line in asks):
        return found
    return found + sorting(output, asks, inputs)


if __name__ == "__main__":
    sys.exit(skill_check.main(__file__, broken))
