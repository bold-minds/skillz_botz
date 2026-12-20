#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["jsonschema==4.26.0", "skill-check @ git+https://github.com/bold-minds/skillz_botz@c4614bf940529e6230162685aae49189b918caa1#subdirectory=skill_check"]
# ///
"""Check sort-words' reply and the files it writes against the skill's `## Out` section."""

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import jsonschema
import skill_check

type Broken = list[tuple[str, object]]

HERE = Path(__file__).resolve().parents[1]
SORTED_KINDS = ("said", "comment", "answer")
LISTS = {"wants": "want", "ruled_out": "thing", "replaced": "was"}
WRITTEN = [["wants.json", "sorted.json"], ["sorted.json"]]  # sorting anything moves `through`
WROTE = re.compile(r"Wrote: \S.*")
NOTHING_NEW = re.compile(r"Nothing new since (W\d+)\.")
QUESTION = re.compile(r"Q(\d+): (.+) Pick: (\S.*)")


def read(path: Path) -> Any:  # ruff: ignore[any-type]: the file can contain any JSON
    """Read a JSON file, or return None if it can't be read."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None


def fits(name: str, held: Any) -> bool:  # ruff: ignore[any-type]: the file can contain any JSON
    """Return whether the JSON matches the schema in `<name>.schema.json`."""
    try:
        jsonschema.validate(held, read(HERE / f"{name}.schema.json"))
    except jsonschema.ValidationError:
        return False
    return True


def reply_form(output: list[str], asks: list[str]) -> Broken:
    """Check that the reply takes exactly one of the three forms."""
    missing = [line for line in asks if line.startswith("Missing:")]
    wrote = bool(output) and all(WROTE.fullmatch(line) for line in output)
    new = len(output) == 1 and bool(NOTHING_NEW.fullmatch(output[0]))
    right = (not output and asks and len(missing) in {0, len(asks)}) or (wrote and not missing) or (new and not asks)
    return [] if right else [("reply-form", "reply")]


def wrote_lines(output: list[str], out: Path) -> Broken:
    """Check the `Wrote:` lines against the files and against what `.wants.json` contained."""
    lines = [line for line in output if WROTE.fullmatch(line)]
    if not lines:
        return []
    named = [Path(line.removeprefix("Wrote: ")).resolve() for line in lines]
    names = [path.name if path.parent == out.resolve() else str(path) for path in named]
    old = read(out / ".wants.json")
    changed = old != read(out / "wants.json")  # when there is no .wants.json, wants.json is new
    right = names in WRITTEN and ("wants.json" in names) == changed
    return [] if right else [("wrote-lines", lines[0])]


def files_there(output: list[str]) -> Broken:
    """Find a file named in a `Wrote:` line that doesn't exist or can't be read as JSON."""
    named = [Path(line.removeprefix("Wrote: ")) for line in output if WROTE.fullmatch(line)]
    return [("files-there", path) for path in named if read(path) is None]


def entries(words: Path) -> list[dict[str, str]] | None:
    """Read words.json, or return None unless it is a list of entries with an id, a kind and words, all strings."""
    held = read(words)
    keys = ("id", "kind", "words")
    ok = isinstance(held, list) and all(
        isinstance(each, dict) and all(isinstance(each.get(key), str) for key in keys) for each in held
    )
    return held if ok else None


def standing(wants: dict[str, Any]) -> list[dict[str, Any]]:
    """List the items that still stand: the wants and the things ruled out."""
    return [*wants["wants"], *wants["ruled_out"]]


def placed(wants: dict[str, Any], sorted_: dict[str, Any]) -> set[str]:
    """Return the ids of the entries placed somewhere in the two files."""
    items = [item for name in LISTS for item in wants[name]]
    return {item["word"] for item in items} | set(sorted_["nothing"]) | set(sorted_["asked"])


def placing(wants: dict[str, Any], sorted_: dict[str, Any], held: list[dict[str, str]]) -> Broken:
    """Check where the entries are placed: `through`, the entries up to it, and the kinds that must be left out."""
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
    """Find a quote that isn't in the words of the entry its `word` points to."""
    said = {each["id"]: each["words"] for each in held}
    items = [item for name in LISTS for item in wants[name]]
    return [("quotes-exact", item["word"]) for item in items if item["quote"] not in said.get(item["word"], "")]


def agreed_exact(wants: dict[str, Any], held: list[dict[str, str]]) -> Broken:
    """Find an `agreed` that isn't in the `about` of the entry its `word` points to."""
    about = {each["id"]: each.get("about", "") for each in held}
    items = [item for name in LISTS for item in wants[name] if "agreed" in item]
    return [("agreed-exact", item["word"]) for item in items if item["agreed"] not in about.get(item["word"], "")]


def key(item: dict[str, Any]) -> tuple[str, str, str | None]:
    """Return what a later step tells an item apart by: its entry, its quote and what it agreed to."""
    return item["word"], item["quote"], item.get("agreed")


def agreed_apart(wants: dict[str, Any], held: list[dict[str, str]]) -> Broken:
    """Find an item that a later step can't tell apart from another item with the same entry and quote.

    Each of those items needs an `agreed`, and a replaced one can't have the same one as a want that stands. An entry
    whose `about` is empty has nothing to copy, so its items are left alone.
    """
    about = {each["id"]: each.get("about", "").strip() for each in held}
    items = [(name, item) for name in LISTS for item in wants[name] if about.get(item["word"])]
    shared = Counter((item["word"], item["quote"]) for _, item in items)
    stands = {key(want) for want in wants["wants"]}
    return [
        ("agreed-apart", item[LISTS[name]])
        for name, item in items
        if shared[item["word"], item["quote"]] > 1
        and ("agreed" not in item or (name == "replaced" and key(item) in stands))
    ]


def replacing(wants: dict[str, Any], held: list[dict[str, str]]) -> Broken:
    """Check the `by` of each replaced item."""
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
    """Find a replaced item that also still stands, with the same `word` and its `was` as the `want` or `thing`."""
    texts = {(each["word"], each.get("want") or each["thing"]) for each in standing(wants)}
    return [("replaced-gone", item["word"]) for item in wants["replaced"] if (item["word"], item["was"]) in texts]


def holds(text: str, term: str) -> bool:
    """Return whether a text contains a term as a whole word or phrase.

    A term written in lower case matches in any case. A term with a capital letter, such as an app's name,
    matches only as it is written, so "LINE" doesn't match the everyday word "line".
    """
    flags = 0 if term != term.lower() else re.IGNORECASE
    return bool(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text, flags))


def terms_absent(wants: dict[str, Any]) -> Broken:
    """Find a want that contains a ruled-out term."""
    terms = {term for each in wants["ruled_out"] for term in each["terms"]}
    return [
        ("terms-absent", want["word"]) for want in wants["wants"] if any(holds(want["want"], term) for term in terms)
    ]


LEFT_OUT = re.compile(r"\b(left out|leave \w+(?: \w+)? out|out for now|not wanted|no longer wanted)\b", re.IGNORECASE)


def plain_no_ruled_out(wants: dict[str, Any]) -> Broken:
    """Find a want that only says something is left out, because a plain no belongs in `ruled_out`."""
    return [("no-in-ruled-out", want["word"]) for want in wants["wants"] if LEFT_OUT.search(want["want"])]


NEGATED = re.compile(r"\b(?:no|not|without|never)\b(?:\W+\w+){0,3}\W*$", re.IGNORECASE)


def uses(text: str, term: str) -> bool:
    """Return whether a text uses a term for anything other than saying no to it, as in "no lead-by-lead summary"."""
    flags = 0 if term != term.lower() else re.IGNORECASE
    found = re.finditer(rf"(?<!\w){re.escape(term)}(?!\w)", text, flags)
    return any(not NEGATED.search(text[: each.start()]) for each in found)


def terms_stand(wants: dict[str, Any], held: list[dict[str, str]]) -> Broken:
    """Find a ruled-out term used in the owner's standing words that came after they said no to it.

    Those words are an entry that a want comes from, which comes after the no and isn't itself a no. Earlier words
    that mention the thing are fine, because the later no replaced them.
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
LONG_ABOUT = 8  # how many sentences the `about` of a short yes needs before it counts as a list of things agreed to
SHORT_YES = 3  # the most words a reply can have and still count as only agreeing, such as "yes" or "looks good"
FEW_WANTS = 3  # a yes to something that long that produces fewer wants than this has lumped them together


def approvals_split(wants: dict[str, Any], held: list[dict[str, str]]) -> Broken:
    """Find a short yes to something long, such as a whole page, that produced too few wants."""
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
    """Return whether the terms are unchanged, except for some that grew into longer names that contain them."""
    holds_ = [[holds(other, term) for other in new] for term in old]
    return all(map(any, holds_)) and all(map(any, zip(*holds_, strict=True))) if old else not new


def same_item(name: str, before: dict[str, Any], now: dict[str, Any]) -> bool:
    """Return whether an item is unchanged, apart from the changes an earlier item may have.

    Its `terms` may grow, a replaced item's `by` may change, and it may be given an `agreed` it didn't have.
    """
    if "agreed" not in before:
        now = {field: value for field, value in now.items() if field != "agreed"}
    if name == "ruled_out":
        return is_longer(before["terms"], now["terms"]) and {**before, "terms": 0} == {**now, "terms": 0}
    if name == "replaced":
        return {**before, "by": 0} == {**now, "by": 0}
    return before == now


def earlier_kept(wants: dict[str, Any], old: Any) -> Broken:  # ruff: ignore[any-type]: the file can contain any JSON
    """Find an item from `.wants.json` that is neither unchanged in its old place nor moved into `replaced`."""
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
    """Check that open-wants.json contains the reply's questions, and exists exactly when `asked` has entries."""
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
    """Check the files, as far as the given inputs allow."""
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
    found += placing(wants, sorted_, held) + quotes(wants, held) + agreed_exact(wants, held)
    found += agreed_apart(wants, held) + replacing(wants, held)
    return found + terms_stand(wants, held) + approvals_split(wants, held)


def broken(output: list[str], asks: list[str], inputs: dict[str, str]) -> Broken:
    """Find every rule the reply breaks, with the rule's id and where it breaks."""
    found = reply_form(output, asks)
    if "out" not in inputs or any(line.startswith("Missing:") for line in asks):
        return found
    return found + sorting(output, asks, inputs)


if __name__ == "__main__":
    sys.exit(skill_check.main(__file__, broken))
