#!/usr/bin/env python3
"""Check a skill folder against write-skill's rules for a skill file.

Usage: python3 check-skill.py <skill folder>
  skill folder: <skills folder>/<name>/, holding SKILL.md, and any reference files and scripts/

Fails:
  - no SKILL.md;
  - a frontmatter `name` that isn't the folder's name, or isn't two words `action-object`; no `description`;
  - `## In`, `## Out`, `## Think`, `## Act` missing or out of order;
  - an Act whose first step doesn't check the inputs against `## In`;
  - Think answers returned, or `check-work` named;
  - graded test cases kept with the skill (an `evals/` or `graders/` folder);
  - a script `scripts/check-*.py` that doesn't print `FAILS:`;
  - a name or phrase from its own test cases or fixtures (an app's title, a quoted phrase, a run of capitalised words)
    in SKILL.md, unless the skill's contract gives it as form wording: a skill is written for every case, never one.
Prints each FAIL, then `FAILS: <n>` last; exits 1 when n > 0.
"""
import glob
import os
import re
import sys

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
    for phrase, where in case_words(folder):
        if re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text, re.I):
            fails.append(f"names {phrase!r}, from a test case ({where}): the skill speaks for every case it will "
                         "meet, so its wording and examples must be general")
    return fails


def case_words(folder):
    """Names and quoted phrases from the skill's test cases and fixtures: an app's title, a quoted phrase of two or
    more words, or a run of capitalised words. One that is also in the skill's contract (after its opening paragraph)
    is the skill's own form wording, a heading or line form every output carries, and is left alone."""
    found = {}
    for root in ("tests/cases", "tests/fixtures"):
        base = os.path.join(folder, root)
        if not os.path.isdir(base):
            continue
        for case in sorted(os.listdir(base)):
            for path in glob.glob(os.path.join(base, case, "**", "*"), recursive=True):
                if not path.endswith((".md", ".json", ".txt")) or not os.path.isfile(path):
                    continue
                t = read(path)
                words = set(re.findall(r"^#+ [A-Z][\w ]*?: (.+?)\s*$", t, re.M))
                words |= {q for q in re.findall(r'"([^"\n\\]{6,80})"', t) if len(q.split()) >= 2}
                words |= set(re.findall(r"\b([A-Z][a-z]+(?: [A-Z][a-z]+)+)\b", t))
                for w in words:
                    found.setdefault(w.strip().lower(), set()).add(f"{root}/{case}")
    # the skill's form wording is in its contract's sections (headings, line forms); its opening paragraph, which may
    # name where the form came from, doesn't count
    contract = os.path.join(folder, "tests", "contract.md")
    form = read(contract).split("\n## ", 1)[-1].lower() if os.path.isfile(contract) else ""
    return sorted((w, sorted(cases)[0]) for w, cases in found.items() if len(w) >= 4 and w not in form)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    fails = check(sys.argv[1])
    for f in fails:
        print(f"FAIL {f}")
    print(f"FAILS: {len(fails)}")
    sys.exit(1 if fails else 0)
