#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["markdown-it-py==4.3.0", "pyyaml==6.0.3"]
# ///
"""Check write-skill's rulings and, with --written, the skill written from them.

Usage (the first line runs it through uv, which fetches the pinned Python and packages):
    check_sort.py <sources>                    checks that every row has a ruling, that the settings are there, that
                                               a row the owner's words overrule quotes the line that does, and that
                                               a row a linter already checks names the linter's config and rule
    check_sort.py <sources> --written <out>    checks that too, and that the written skill contains what the rulings
                                               point to: a teach row's line in the file its ruling names, or else in
                                               SKILL.md, a check row's rule in rules.json, each reference named in
                                               SKILL.md, each old file that is kept, nothing for a dropped row, each
                                               reference's title and `Read when:` line and no link from it to other
                                               markdown, and SKILL.md's frontmatter, hook, title and sections

<sources>/sentences.json lists the rows, as list_rules.py wrote them, and <sources>/rulings.json has a ruling for each
row's id, plus the skill's model and effort under `settings`. An old row that cites the owner, with a date, a `Source:`
line that quotes a ruling, or `the owner` followed by a quote, counts as the owner's words. <out> is the skill's folder
inside its plugin. Prints a line for each broken rule, `<rule> <where>: <what the rule says>. Fix: <its fix>`, with the
wording and the fix taken from rules.json. When nothing is broken, it writes every dropped row to <sources>/dropped.md
with its question, under the reason it was dropped, along with each part of an old script that has no rule and why. It
then prints `Dropped: <n> of <m>, in <the file>`, followed by every other ruling's question as `Q<n>: <question>`, with
the settings' question last. Finally it prints `FAILS: <n>`, unless a file can't be read. Exits 0 when it prints
`FAILS: 0`, and 1 otherwise.
"""

import argparse
import filecmp
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import yaml
from markdown_it import MarkdownIt
from report import ENDS, fail, load, report
from rulings import places, still_said

KEPT = ("teach", "check")
GOES_TO = (*KEPT, "drop")
# the drop reasons that apply only to an old skill's rows, worded as in work-compare.md and work-sort.md
OLD_ONLY = ("another old rule says otherwise", "about the steps Claude took")
OVERRULED = "the owner's words say otherwise"  # the drop reason that needs the owner's line, quoted in `overruled_by`
# the drop reason that needs the linter config and its rule in `linted_by`; it drops the owner's words too, because the
# owner asked that a skill never repeat a linter's rule
LINTED = "a linter already checks it"
LINTED_BY = re.compile(r"(?P<path>/[^:]+): (?P<rule>\S.*)")  # the config's full path, so it never depends on the cwd
# in a reference, a link to a markdown file, with or without a part of it after `#`
MARKDOWN_LINK = re.compile(r"\]\([^)\s]*\.md(?:#[^)\s]*)?\)")
READ_WHEN = re.compile(r"Read when: \S.*")
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
# what shows that an old row cites the owner, outside code: a date, a `Source:` line that quotes a ruling, or `the
# owner` followed by a comma or colon and a quote
CITES = re.compile(
    rf"\b(?:{MONTHS}) \d{{1,2}}(?:st|nd|rd|th)?\b|\b\d{{4}}-\d{{2}}-\d{{2}}\b"
    r"|\ASource: .*[\"“]|\b[Tt]he owner(?: said| asked| wrote| ruled)?[,:][^.]*?[\"“]"
)
CODE = re.compile(r"`[^`\n]*`")
QUESTION = re.compile(r".+ Pick: \S.*")  # how tools/call_skill.py reads a question: one line, as `.` stops at its end
MARKDOWN = MarkdownIt("commonmark")
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---(?:\n|\Z)", re.DOTALL)
TOP = ("h1", "h2")  # the heading levels that make up a SKILL.md's outline: its title and its sections
# the headings a SKILL.md can have, with and without a Think section: its title, then its sections
SHAPES = (["#", "## In", "## Out", "## Think", "## Act"], ["#", "## In", "## Out", "## Act"])
INPUTS = ["Input", "What it must hold"]  # the column headers of the table under `## In`
STEP = re.compile(r"\d+\. ")
# the library every skill's check is built on, at its pinned version, as a check's header lists it
LIBRARY = json.loads((Path(__file__).resolve().parents[1] / "library.json").read_text(encoding="utf-8"))["skill_check"]


def lines_of(path: Path) -> set[str] | None:
    """Read a written file's non-blank lines, without the space around them; return None when it can't be read."""
    try:
        return {line.strip() for line in path.read_text(encoding="utf-8").splitlines()} - {""}
    except OSError, ValueError:
        return None


def split(text: str) -> tuple[dict[str, Any], str]:
    """Split a SKILL.md into its frontmatter fields, which are empty when it isn't YAML, and the text after them."""
    front = FRONTMATTER.match(text)
    try:
        fields = yaml.safe_load(front[1]) if front else {}
    except yaml.YAMLError:
        fields = {}
    return fields if isinstance(fields, dict) else {}, text[front.end() :] if front else text


def sections(body: str) -> tuple[list[str], dict[str, list[str]]]:
    """Return a SKILL.md's title and section headings in order, with the title as `#`, and the lines under each one."""
    lines = body.splitlines()
    heads = [head for head in MARKDOWN.parse("\n".join(lines)) if head.type == "heading_open" and head.tag in TOP]
    marks = ["#" if head.tag == "h1" else lines[head.map[0]].strip() for head in heads]
    ends = [*(head.map[0] for head in heads[1:]), len(lines)]
    return (
        marks,
        {  # only the non-blank lines
            mark: [line.rstrip() for line in lines[head.map[1] : end] if line.strip()]
            for mark, head, end in zip(marks, heads, ends, strict=True)
        },
    )


def starts(out: Path, fields: dict[str, Any]) -> bool:
    """Return whether a skill only starts a workflow: its `metadata` has `starts`, naming a file in its plugin."""
    metadata = fields.get("metadata")
    workflow = metadata.get("starts") if isinstance(metadata, dict) else None
    return bool(workflow) and (out.parents[1] / str(workflow)).is_file()


def misfit(
    out: Path, fields: dict[str, Any], act: list[str], settings: dict[str, Any], kept: set[str]
) -> dict[str, bool]:
    """Check what lets a skill be started by name and verify its own work: its inputs, model, effort, check and hook.

    A skill that only starts a workflow is exempt from all of this. When a skill doesn't have exactly one check, not
    counting an old one among the files it `kept`, it isn't also told what is wrong with the check, its hook and its
    last step. A skill that runs in its own context (`context: fork`) has no hook, since Claude Code doesn't run one
    for it, and its caller waits for it to finish.
    """
    if starts(out, fields):
        return {}
    checks = [check for check in (out / "scripts").glob("check_*.py") if f"scripts/{check.name}" not in kept]
    check = checks[0] if len(checks) == 1 else None
    code = check.read_text(encoding="utf-8") if check else ""
    command = f'"${{CLAUDE_PLUGIN_ROOT}}"/skills/{out.name}/scripts/{check.name if check else ""} --hook'
    hooks = {"Stop": [{"hooks": [{"type": "command", "command": command, "once": True}]}]}
    wanted = (None, False) if fields.get("context") == "fork" else (hooks, None)
    last = "\n".join(act[max((number for number, line in enumerate(act) if STEP.match(line)), default=0) :])
    return {
        "W10": not isinstance(fields.get("arguments"), list)
        or any(fields.get(name) != settings.get(name) for name in ("model", "effort")),
        "W11": check is not None
        and not ((fields.get("hooks"), fields.get("background")) == wanted and os.access(check, os.X_OK)),
        "W12": check is None,
        "W14": check is not None
        and not (f"${{CLAUDE_SKILL_DIR}}/scripts/{check.name}" in last and "never through `python`" in last),
        "W16": check is not None and not (f'"{LIBRARY}"' in code and ENDS.search(code)),
    }


def misshapen(out: Path, settings: dict[str, Any], kept: set[str]) -> list[str]:
    """Check a readable SKILL.md against the layout every skill has; return a line for each rule it breaks."""
    fields, body = split((out / "SKILL.md").read_text(encoding="utf-8"))
    if not fields:
        return [fail("W7", out / "SKILL.md")]  # every other rule on the frontmatter would break too
    marks, under = sections(body)
    think, act = under.get("## Think"), under.get("## Act", [])
    arguments = fields.get("arguments")
    names = [str(name) for name in arguments] if isinstance(arguments, list) else []
    table = [[cell.strip() for cell in line.strip("|").split("|")] for line in under.get("## In", []) if line[0] == "|"]
    filled = re.compile(rf"(?<!\\)\$(?:{'|'.join(['ARGUMENTS', r'\d+', *map(re.escape, names)])})\b")
    broken = {
        "W5": fields.get("name") != out.name,
        "W6": marks not in SHAPES,
        "W7": not fields.get("description"),
        "W8": think is not None and not (think and all(line.endswith("?") for line in think)),
        "W9": "## In" not in "".join(act[:1]),
        "W13": table[:1] != [INPUTS] or [row[0] for row in table[2:]] != [f"`{name}`" for name in names],
        "W15": filled.search(body) is not None,
    } | misfit(out, fields, act, settings, kept)
    return [fail(rule, out / "SKILL.md") for rule, is_broken in broken.items() if is_broken]


def cites(row: dict[str, Any]) -> bool:
    """Return whether an old row cites the owner, which makes it the owner's words too; a rule on steps never does."""
    old = row["source"].startswith("old:") and row.get("reads") != "steps"
    return old and CITES.search(CODE.sub("", row["text"])) is not None


def owners(rows: list[dict[str, Any]]) -> set[str]:
    """Return the text of every row of the owner's words, counting each old row that cites the owner."""
    return {row["text"] for row in rows if not row["source"].startswith("old:") or cites(row)}


def overruled(row: dict[str, Any], ruling: dict[str, Any], said: set[str]) -> str:
    """Find the rule a dropped row breaks when the owner's words don't overrule it; return its id, or an empty string.

    `said` contains the text of every row of the owner's words. A row is overruled only when its ruling quotes one of
    them, other than the row itself, in `overruled_by`. An old row that cites the owner can also be dropped because a
    linter already checks it, which `unsorted` checks first.
    """
    quote = ruling.get("overruled_by")
    shown = ruling.get("reason") == OVERRULED and isinstance(quote, str) and quote in said - {row["text"]}
    if cites(row) and not shown and ruling.get("reason") != LINTED:
        return "S11"
    return "S10" if ruling.get("reason") == OVERRULED and not shown else ""


def linted(ruling: dict[str, Any]) -> bool:
    """Return whether a ruling's `linted_by` points to a linter config, by its full path, that contains the rule.

    The rule has to appear as a whole name, so `kebab-case` isn't found inside `kebab-case-strict`.
    """
    found = LINTED_BY.fullmatch(str(ruling.get("linted_by", "")))
    if not found:
        return False
    try:
        config = Path(found["path"]).read_text(encoding="utf-8")
    except OSError, ValueError:
        return False
    return re.search(rf"(?<![\w-]){re.escape(found['rule'])}(?![\w-])", config) is not None


def unsorted(row: dict[str, Any], ruling: dict[str, Any], said: set[str]) -> str:
    """Find the sorting rule a row's ruling breaks; return its id, or an empty string when it breaks none.

    `said` contains the text of every row of the owner's words, which a ruling can quote as the line that overrules it.
    """
    if ruling.get("goes_to") not in GOES_TO:
        return "S2"
    if row.get("reads") == "steps" and ruling["goes_to"] != "drop":
        return "S6"
    dropped = ruling["goes_to"] == "drop"
    if dropped and ruling.get("reason") in OLD_ONLY and not row["source"].startswith("old:"):
        return "S9"
    if dropped and ruling.get("reason") == LINTED and not linted(ruling):
        return "S12"
    if dropped and (broken := overruled(row, ruling, said)):
        return broken
    needed = dropped and not row["text"].startswith("#")
    return "S3" if not asks(ruling, needed=needed) or (needed and not ruling.get("reason")) else ""


def paired(ruled: list[tuple[dict[str, str], dict[str, Any]]]) -> tuple[list[str], list[str]]:
    """Check each ruling that marks its row `same_as` another row against that row, in the rulings and in the skill.

    Returns a line for each row whose `same_as` names no row it can share a place with, then a line for each row said
    in a different place from the row it names. A taught row and a checked row never share a place.
    """
    kept = {row["id"]: ruling for row, ruling in ruled if ruling.get("goes_to") in KEPT}
    loose, apart = [], []
    for row, ruling in ((row, ruling) for row, ruling in ruled if row["id"] in kept and "same_as" in ruling):
        other = kept.get(str(ruling["same_as"]), ruling)
        if "same_as" in other:
            loose.append(fail("S8", named(row)))
        elif ruling["goes_to"] == other["goes_to"] and place(ruling) != place(other):
            apart.append(fail("W19", named(row)))
    return loose, apart


def place(ruling: dict[str, Any]) -> set[tuple[str, str]]:
    """Return where the skill says a kept row: its file and the line in it, or its rule when the row is checked."""
    names = ("rule",) if ruling["goes_to"] == "check" else ("file", "line")
    return places({name: ruling[name] for name in names if name in ruling})


def asks(ruling: dict[str, Any], *, needed: bool = False) -> bool:
    """Return whether a ruling's question is one line ending in a pick or, with no question, whether it needs none."""
    question = ruling.get("question")
    return (
        isinstance(question, str) and QUESTION.fullmatch(question) is not None if "question" in ruling else not needed
    )


def named(row: dict[str, str]) -> str:
    """Describe a row in one line: its id and its text."""
    return f"{row['id']} {json.dumps(row['text'], ensure_ascii=False)}"


def unread_references(out: Path) -> list[str]:
    """Check each reference file: it starts with its title and a `Read when:` line, and points to no other markdown.

    Returns a line for each reference that links to a markdown file or names another of the skill's references, then a
    line for each one that doesn't start with a title followed by `Read when:`.
    """
    references = sorted((out / "references").glob("*.md"))
    linking, unheaded = [], []
    for file in references:
        try:
            text = file.read_text(encoding="utf-8")
        except OSError, ValueError:
            text = ""  # a file that can't be read has no title either
        others = [other.name for other in references if other != file]
        if MARKDOWN_LINK.search(text) or any(re.search(rf"(?<![\w.-]){re.escape(name)}\b", text) for name in others):
            linking.append(fail("W20", file.relative_to(out)))
        title, read_when = ([line.strip() for line in text.splitlines() if line.strip()] + ["", ""])[:2]
        if not title.startswith("# ") or not READ_WHEN.fullmatch(read_when):
            unheaded.append(fail("W21", file.relative_to(out)))
    return linking + unheaded


def rules_of(out: Path) -> dict[str, str]:
    """Read the written skill's rules, each one's wording by its id; return none when rules.json can't be read."""
    rules = load(out / "rules.json")
    listed = rules if isinstance(rules, list) else []
    return {rule.get("id"): rule.get("rule") for rule in listed if isinstance(rule, dict)}


def unwritten(
    sources: Path, out: Path, ruled: list[tuple[dict[str, str], dict[str, Any]]], settings: dict[str, Any]
) -> list[str]:
    """Check the written skill, which has a SKILL.md, against the rulings, each paired with its row.

    Returns a line for each teach row whose file doesn't contain its line, each check row whose rule isn't in
    rules.json, each old file that was kept but isn't there unchanged or was dropped but is still there, each dropped
    row that is still written, each reference file SKILL.md doesn't mention, each problem with a reference's start or
    its links, and each problem with SKILL.md's layout.
    """
    skill_md, rules = (out / "SKILL.md").read_text(encoding="utf-8"), rules_of(out)
    said = still_said(out, {row["id"]: ruling for row, ruling in ruled})
    fails, references, kept = [], set(), set()
    for row, ruling in ruled:
        file, line, old = str(ruling.get("file", "SKILL.md")), ruling.get("line"), row["source"].removeprefix("old:")
        broken = {"W18": row["id"] in said}
        if row["text"] == f"The file {old}":
            there = (out / old).is_file() and filecmp.cmp(sources / "old" / old, out / old, shallow=False)
            broken["W17"] = {"teach": not there, "drop": there}.get(ruling.get("goes_to"), False)
        if ruling.get("goes_to") == "teach":
            references.add(file)
            broken["W2"] = not (isinstance(line, str) and line.strip() in (lines_of(out / file) or ()))
            if "W17" in broken:
                kept.add(old)
        elif ruling.get("goes_to") == "check":
            broken["W3"] = ruling.get("rule") not in rules
        fails += [fail(rule, named(row)) for rule, is_broken in broken.items() if is_broken]
    unnamed = [file for file in sorted(references - {"SKILL.md"}) if file not in skill_md]
    return fails + [fail("W4", file) for file in unnamed] + unread_references(out) + misshapen(out, settings, kept)


def tell(
    sources: Path, ruled: list[tuple[dict[str, str], dict[str, Any]]], settings: dict[str, Any], rules: dict[str, str]
) -> list[str]:
    """Write the dropped rows to dropped.md; return the line that counts them, then the other rulings' questions.

    A dropped heading may have no reason and no question. After the dropped rows come the kept rows that are said in
    the same place as another row, each with that row and either the line that says it or the wording of the rule in
    the written skill's `rules` that holds it. Last come the parts of the old scripts that have no rule, and so no
    row.
    """
    path, names = sources / "dropped.md", {row["id"]: named(row) for row, _ in ruled}
    dropped = [(row, ruling) for row, ruling in ruled if ruling["goes_to"] == "drop"]
    kept = [(row, ruling) for row, ruling in ruled if ruling["goes_to"] != "drop"]
    # for each line: its heading, its words, and what follows them, if anything
    noted = [
        (str(ruling.get("reason", "a heading")), f"{named(row)}, in {row['source']}", ruling.get("question"))
        for row, ruling in dropped
    ]
    for row, ruling in kept:
        if "same_as" in ruling:
            said = ruling.get("line") if ruling["goes_to"] == "teach" else rules.get(ruling.get("rule"))
            pair = f"{named(row)}, in {row['source']}, as {names[ruling['same_as']]}"
            noted.append(("kept, and said once with another row", pair, said))
    none = [entry for entry in load(sources / "old-rules.json") or [] if "none" in entry]
    noted += [("part of an old script with no rule", f"{e['unit']}, line {e['line']}", e["none"]) for e in none]
    listed: dict[str, str] = {}
    for heading, words, more in noted:
        listed[heading] = listed.get(heading, f"\n## {heading}\n\n") + f"- {words}{f': {more}' if more else ''}\n"
    path.write_text(f"# Dropped\n{''.join(listed.values())}", encoding="utf-8")
    asked = [ruling["question"] for ruling in [*(ruling for _, ruling in kept), settings] if "question" in ruling]
    questions = [f"Q{number}: {question}" for number, question in enumerate(asked, 1)]
    return [f"Dropped: {len(dropped)} of {len(ruled)}, in {path}", *questions]


def check(sources: Path, out: Path | None) -> tuple[list[str], int | None]:
    """Check the rulings against the rows and, when given the skill's folder, the written skill against the rulings.

    Returns a line for each broken rule or, when none is broken, what the rulings report, along with how many rules are
    broken, or None when a file can't be read.
    """
    rows, rulings = load(sources / "sentences.json"), load(sources / "rulings.json")
    for found, kind, name in ((rows, list, "sentences.json"), (rulings, dict, "rulings.json")):
        if not isinstance(found, kind):
            return [fail("S1", sources / name)], None
    if out and lines_of(out / "SKILL.md") is None:
        return [fail("W1", out / "SKILL.md")], None
    ruled = [(row, ruling if isinstance(ruling := rulings.get(row["id"]), dict) else {}) for row in rows]
    said = owners(rows)
    fails = [fail(rule, named(row)) for row, ruling in ruled if (rule := unsorted(row, ruling, said))]
    settings = found if isinstance(found := rulings.get("settings"), dict) else {}
    if not (settings.get("model") and settings.get("effort") and asks(settings)):
        fails.append(fail("S7", sources / "rulings.json"))
    loose, apart = paired(ruled)
    fails += loose + (unwritten(sources, out, ruled, settings) + apart if out else [])
    return fails or tell(sources, ruled, settings, rules_of(out) if out else {}), len(fails)


def main(argv: list[str] | None = None) -> int:
    """Check the folders given on the command line and print the result; return 0 when no rule is broken, else 1."""
    parser = argparse.ArgumentParser(description="Check write-skill's rulings, and the skill written from them.")
    parser.add_argument("sources", type=Path, help="the folder with sentences.json and rulings.json")
    parser.add_argument("--written", type=Path, metavar="OUT", help="the skill's folder, to check what was written too")
    args = parser.parse_args(argv)
    return report(*check(args.sources, args.written.resolve() if args.written else None))


if __name__ == "__main__":
    sys.exit(main())
