#!/usr/bin/env python3
"""Read and write the owner's decisions file, and build the decision page from it.

Usage:
  decisions.py page  <decisions.md> <out.html>              the page, from templates/decide.html
  decisions.py apply <decisions.md> <calls file> <date>      the owner's calls, written into decisions.md
  decisions.py check <decisions.md>                          the file's form: prints each FAIL, then `FAILS: <n>`

decisions.md, in this form and no other:
  # Decisions: <area>

  ## Proposals

  ### P1
  Proposal: <one plain sentence, a rule no source states yet>
  Why: <one line>
  Pick: accept | reject
  Status: open | accepted | changed: <the sentence as the owner changed it> | rejected
  Decided: <date>                     once Status isn't open

  ## Questions

  ### Q1
  Question: <what must be chosen: the rule, and the sources that disagree or leave it open>
  Blocks: <what the reference can't hold until it is>
  Pick: <one named answer: the default>
  Why: <one line naming the source the default comes from>
  Status: open | answered: <the answer>
  Decided: <date>                     once Status isn't open

The calls file is the `lines` field the page saves to its store, one line per call:
  P1: accept | P2: change: <sentence> | P3: reject | Q1: pick | Q2: answer: <text>
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "templates", "decide.html")
P_KEYS = ("Proposal", "Why", "Pick", "Status", "Decided")
Q_KEYS = ("Question", "Blocks", "Pick", "Why", "Status", "Decided")


def parse(text):
    title = (re.search(r"^# Decisions: (.+)$", text, re.M) or [None, ""])[1].strip()
    out = {"title": title, "proposals": [], "questions": []}
    part = None
    for line in text.splitlines():
        if line.startswith("## "):
            part = {"## Proposals": "proposals", "## Questions": "questions"}.get(line.strip())
        elif line.startswith("### ") and part:
            out[part].append({"id": line[4:].strip()})
        elif part and out[part] and ": " in line:
            k, v = line.split(": ", 1)
            out[part][-1][k.strip()] = v.strip()
    return out


def render(d):
    lines = [f"# Decisions: {d['title']}", "", "## Proposals", ""]
    for p in d["proposals"]:
        lines += [f"### {p['id']}"] + [f"{k}: {p[k]}" for k in P_KEYS if p.get(k)] + [""]
    lines += ["## Questions", ""]
    for q in d["questions"]:
        lines += [f"### {q['id']}"] + [f"{k}: {q[k]}" for k in Q_KEYS if q.get(k)] + [""]
    return "\n".join(lines)


def problems(d):
    fails = []
    if not d["title"]:
        fails.append("no `# Decisions: <area>` title")
    for kind, items, need, pid in (("proposal", d["proposals"], ("Proposal", "Why", "Pick", "Status"), r"P\d+"),
                                   ("question", d["questions"], ("Question", "Blocks", "Pick", "Why", "Status"), r"Q\d+")):
        seen = set()
        for i in items:
            if not re.fullmatch(pid, i["id"]) or i["id"] in seen:
                fails.append(f"{kind} id {i['id']!r} isn't a new {pid[0]}<n>")
            seen.add(i["id"])
            for k in need:
                if not i.get(k):
                    fails.append(f"{i['id']} has no `{k}:` line")
            st = i.get("Status", "")
            ok = (re.fullmatch(r"open|accepted|rejected|changed: .+", st) if kind == "proposal"
                  else re.fullmatch(r"open|answered: .+", st))
            if st and not ok:
                fails.append(f"{i['id']} Status {st!r} isn't one the file allows")
            if st and st != "open" and not i.get("Decided"):
                fails.append(f"{i['id']} is decided but has no `Decided:` date")
            if kind == "proposal" and i.get("Pick") not in (None, "accept", "reject"):
                fails.append(f"{i['id']} Pick isn't accept or reject")
            # a path or an address (`/items`, `https://…`) names one thing; any other `/` offers two
            pick = re.sub(r"(?<!\S)(?:/\S*|\w+://\S*)", "", i.get("Pick", ""))
            if kind == "question" and re.search(r"\bor\b|\beither\b|/", pick, re.I):
                fails.append(f"{i['id']} Pick isn't one named answer")
    return fails


def page(d, out):
    data = {"title": d["title"],
            "proposals": [{"id": p["id"], "text": p.get("Proposal", ""), "why": p.get("Why", ""), "pick": p.get("Pick", ""),
                           "status": p.get("Status", "open"), "decided": p.get("Decided", "")} for p in d["proposals"]],
            "questions": [{"id": q["id"], "question": q.get("Question", ""), "blocks": q.get("Blocks", ""),
                           "why": q.get("Why", ""), "pick": q.get("Pick", ""), "status": q.get("Status", "open"),
                           "decided": q.get("Decided", "")} for q in d["questions"]]}
    with open(TEMPLATE, encoding="utf-8") as f:
        html = f.read()
    blob = json.dumps(data).replace("<", "\\u003c")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html.replace("/*DATA*/", blob, 1))


def apply(d, calls, date):
    byid = {i["id"]: i for i in d["proposals"] + d["questions"]}
    fails = []
    for line in calls.splitlines():
        if not line.strip():
            continue
        m = re.match(r"^\s*([PQ]\d+):\s*(accept|reject|pick|change|answer)(?::\s*(.*))?\s*$", line)
        if not m or m.group(1) not in byid:
            fails.append(f"can't read the call {line.strip()!r}")
            continue
        i, call, text = byid[m.group(1)], m.group(2), (m.group(3) or "").strip()
        if call in ("change", "answer") and not text:
            fails.append(f"{i['id']}: {call} with no words")
            continue
        i["Status"] = {"accept": "accepted", "reject": "rejected", "change": f"changed: {text}",
                       "pick": f"answered: {i.get('Pick', '')}", "answer": f"answered: {text}"}[call]
        i["Decided"] = date
    return fails


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("page", "apply", "check") or len(a) != {"page": 3, "apply": 4, "check": 2}[a[0]]:
        print(__doc__)
        sys.exit(2)
    with open(a[1], encoding="utf-8") as f:
        d = parse(f.read())
    if a[0] == "page":
        page(d, a[2])
        fails = problems(d)
    elif a[0] == "apply":
        with open(a[2], encoding="utf-8") as f:
            fails = apply(d, f.read(), a[3])
        if not fails:
            with open(a[1], "w", encoding="utf-8") as f:
                f.write(render(d))
        fails += problems(d)
    else:
        fails = problems(d)
    for x in fails:
        print(f"FAIL {x}")
    print(f"FAILS: {len(fails)}")
    sys.exit(1 if fails else 0)
