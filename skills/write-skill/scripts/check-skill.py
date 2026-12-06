#!/usr/bin/env python3
"""Check a skill folder against write-skill's rules for a skill file.

Usage: python3 check-skill.py <skill folder>
  skill folder: <skills folder>/<name>/, holding SKILL.md, and any reference files and scripts/

Fails:
  - no SKILL.md;
  - a frontmatter `name` that isn't the folder's name, or isn't two words `action-object`; no `description`;
  - over 600 words, counting SKILL.md and every other text file in the folder outside scripts/,
    tests/ and evals/;
  - `## In`, `## Out`, `## Think`, `## Act` missing or out of order;
  - an Act whose first step doesn't check the inputs against `## In`;
  - Think answers returned, or `check-work` named;
  - graded test cases kept with the skill (an `evals/` or `graders/` folder);
  - a script `scripts/check-*.py` that doesn't print `FAILS:`.
Prints each FAIL, then `FAILS: <n>` last; exits 1 when n > 0.
"""
import glob
import os
import re
import sys

MAX_WORDS = 600
TEXT = (".md", ".txt", ".html", ".json", ".yaml", ".yml")
NOT_THE_SKILL = {"scripts", "tests", "evals"}  # scripts it runs, and its tests, aren't text the model reads


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def check(folder):
    fails = []
    skill_md = os.path.join(folder, "SKILL.md")
    if not os.path.isfile(skill_md):
        return [f"no SKILL.md in {folder}"]
    text = read(skill_md)

    fm = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    front = fm.group(1) if fm else ""
    name = re.search(r"^name:\s*(\S+)\s*$", front, re.M)
    folder_name = os.path.basename(os.path.abspath(folder))
    if not name:
        fails.append("frontmatter has no name")
    else:
        if name.group(1) != folder_name:
            fails.append(f"name {name.group(1)!r} isn't the folder's name {folder_name!r}")
        if not re.fullmatch(r"[a-z]+-[a-z]+", name.group(1)):
            fails.append(f"name {name.group(1)!r} isn't two words, action-object")
    desc = re.search(r"^description:\s*(.+)$", front, re.M)
    if not desc or len(desc.group(1).strip()) < 20:
        fails.append("frontmatter has no description")

    words = 0
    for path in glob.glob(os.path.join(folder, "**", "*"), recursive=True):
        rel = os.path.relpath(path, folder)
        if os.path.isfile(path) and path.endswith(TEXT) and rel.split(os.sep)[0] not in NOT_THE_SKILL:
            words += len(read(path).split())
    if words > MAX_WORDS:
        fails.append(f"{words} words with its reference files, over {MAX_WORDS}")

    heads = [h for h in re.findall(r"^## (\w+)\s*$", text, re.M) if h in ("In", "Out", "Think", "Act")]
    if heads != ["In", "Out", "Think", "Act"]:
        fails.append(f"sections are {heads}, not In, Out, Think, Act in that order")
    act = text.split("\n## Act", 1)[1] if "\n## Act" in text else ""
    first = re.search(r"^1\.\s+(.*)$", act, re.M)
    if not first or not re.search(r"\bIn\b", first.group(1)):
        fails.append("Act's first step doesn't check the inputs against `## In`")

    if re.search(r"think answers", text, re.I):
        fails.append("returns Think answers")
    if "check-work" in text:
        fails.append("names check-work")
    for d in ("evals", "graders"):
        if os.path.isdir(os.path.join(folder, d)):
            fails.append(f"keeps graded test cases in {d}/")
    for s in sorted(glob.glob(os.path.join(folder, "scripts", "check-*.py"))):
        if "FAILS:" not in read(s):
            fails.append(f"{os.path.relpath(s, folder)} doesn't print `FAILS:`")
    return fails


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    fails = check(sys.argv[1])
    for f in fails:
        print(f"FAIL {f}")
    print(f"FAILS: {len(fails)}")
    sys.exit(1 if fails else 0)
