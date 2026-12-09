#!/usr/bin/env python3
"""Grade one writing trial of write-reference against contract.md, and nothing else. Every check is code.

Usage: python3 grade.py <case folder> <trial folder> <seconds taken>
  case folder:  cases/<case>/, holding expect.json
  trial folder: the folder the session ran in: case/ (its copy), skills/write-reference/ (the skill it ran),
                reply.json (the session's result event), transcript.jsonl

What the skill's own scripts already check is checked by running them: `check-reference.py` on the written reference
(its output split by kind: form, link, depth, toc, rule, source, linter, time, case, tasks, changes; each kind is a
check that fails only when that kind has a FAIL), `decisions.py check` on decisions.md. On top, one check per line of the
contract they can't see:
  every case  the sources, linter configs and the notes and calls that came in are as they were
  chaos       an input missing (a source that isn't there, a rule asked for that no source states): nothing written,
              SKILL.md as it was, and a `Missing:` line in the reply for each, naming it
  writes      the reference written, check-reference.py `FAILS: 0` split by kind; decisions.md passing
              `decisions.py check` and decide.html byte for byte what `decisions.py page` makes; SKILL.md changed by
              the guides step only (a step running scripts/guides.sh with the area, no read line), scripts/guides.sh the
              template's and the skill's only one; finish.py run after the last change (transcript.jsonl); the reply's fixed lines
              are what finish.py prints on the folder as the trial left it, each its own line, and no other line of those
              kinds
  facts       words some rule must hold (`rules`, regular expressions), words the file must never hold (`absent`: a
              linter's rule, a rule held back for a question, a rule no source states), words a question must hold
              (`questions`: where sources disagree)
  revise      each earlier rule keeps its id (`keep`); each added rule takes the next id (`added`) with the answered
              question as its source; the calls written in dated as given (`answered`, `date`); changes.md
INFO lines report the time and the cost; they don't fail. Prints PASS or FAIL per check, then `FAILS: <n>` last;
exits 1 when n > 0.
"""
import glob
import hashlib
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


checker = load("check_reference", os.path.join(SCRIPTS, "check-reference.py"))
finisher = load("finish", os.path.join(SCRIPTS, "finish.py"))
dec = load("decisions", os.path.join(SCRIPTS, "decisions.py"))
transcript = load("transcript", os.path.join(SCRIPTS, "transcript.py"))

KINDS = ("form", "link", "depth", "toc", "rule", "source", "linter", "time", "case", "tasks", "changes")
REDIRECT = re.compile(r"((?:^|(?<=[\s;&(){}]))>>?\s*[^\s&|]|\bcp\b|\bmv\b|\btee\b|\bsed\s+(?:-\w+\s+)*-i|\bperl\s+-\w*i|"
                      r"decisions\.py\s+apply|\bopen\([^)\n]*,\s*['\"][wa]|\.write_text\()")
FIXED = re.compile(r"^(Files|Publish|Tasks|check-reference\.py|decisions\.py check): |^Ready: (?:yes|no)$|^Q\d+: .+ Pick: ")


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace", newline="") as f:
            return f.read()
    except OSError:
        return ""


def digest(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def grade(case, trial, took):
    with open(os.path.join(case, "expect.json"), encoding="utf-8") as f:
        expect = json.load(f)
    results = []

    def check(cid, ok, detail=""):
        results.append((cid, bool(ok), detail))

    path = lambda rel: os.path.join(trial, rel)
    skill = path(expect["skill"])
    area = expect["area"]
    folder = path(expect["folder"])
    sources = [path(s) for s in expect.get("sources", [])]
    linters = [path(s) for s in expect.get("linters", [])]
    notes = [path(s) for s in expect.get("notes", [])]
    reply = transcript.result(path("transcript.jsonl")).get("result") or ""
    if not reply:
        reply = (checker_json(path("reply.json")) or "")
    ref_path = os.path.join(skill, "references", f"{area}.md")
    frozen = expect.get("frozen", {})
    for rel, was in frozen.items():
        check(f"{rel} as it was", digest(path(rel)) == was)

    if expect["kind"] == "chaos":
        check("no reference written", not os.path.exists(ref_path))
        check("no use tasks written", not os.path.exists(os.path.join(skill, "references", "tests")))
        check("no guides script written", not os.path.exists(os.path.join(skill, "scripts")))
        check("SKILL.md as it was", digest_text(squash(read(os.path.join(skill, "SKILL.md")), area)) == expect["skill_md"]
              and f"references/{area}.md" not in read(os.path.join(skill, "SKILL.md"))
              and "guides.sh" not in read(os.path.join(skill, "SKILL.md")))
        lines = [l for l in reply.split("\n") if l.startswith("Missing: ")]
        for word in expect["missing"]:
            check(f"Missing: line naming {word!r}", any(word in l and l.count(": ") >= 2 for l in lines))
        check("no Ready: yes", "Ready: yes" not in reply)
    else:
        text = read(ref_path)
        check("the reference is written", bool(text), ref_path)
        args = {"sources": sources, "linters": linters, "notes": notes,
                "decisions": os.path.join(folder, "decisions.md") if os.path.isfile(os.path.join(folder, "decisions.md")) else None,
                "changes": os.path.join(folder, "changes.md") if os.path.isfile(os.path.join(folder, "changes.md")) else None}
        fails = checker.check(skill, area, args) if text else []
        for kind in KINDS:
            check(f"check-reference {kind}", text and not [f for f in fails if f.startswith(kind + ":")],
                  "; ".join(f for f in fails if f.startswith(kind + ":"))[:300])
        check("check-reference prints no FAIL", text and not fails)
        dpath = os.path.join(folder, "decisions.md")
        if os.path.isfile(dpath):
            check("decisions.md passes decisions.py check", not dec.problems(dec.parse(read(dpath))))
            made = os.path.join(trial, "decide.expected.html")
            dec.page(dec.parse(read(dpath)), made)
            check("decide.html is what decisions.py page makes", read(made) == read(os.path.join(folder, "decide.html")))
            os.remove(made)
        else:
            check("decisions.md present when something is held back", not expect.get("questions"))
        # SKILL.md changed by the guides step only; the one script is the template's
        check("SKILL.md changed by the guides step only",
              digest_text(squash(read(os.path.join(skill, "SKILL.md")), area)) == expect["skill_md"])
        script = os.path.join(skill, "scripts", "guides.sh")
        check("scripts/guides.sh is the template's, executable",
              digest(script) == digest(os.path.join(SCRIPTS, "..", "templates", "guides.sh")) and os.access(script, os.X_OK))
        check("no second guides script", len(glob.glob(os.path.join(skill, "scripts", "guide*"))) == 1)
        # finish.py ran after the last change
        calls = transcript.calls(path("transcript.jsonl"))
        last_write = last_finish = -1
        for n, (name, inp) in enumerate(calls):
            cmd = inp.get("command", "") if name == "Bash" else ""
            if name == "Bash" and "finish.py" in cmd:
                last_finish = n
            elif name in ("Write", "Edit", "MultiEdit") or (name == "Bash" and REDIRECT.search(cmd)):
                last_write = n
        check("finish.py ran after the last change", last_finish > last_write >= -1 and last_finish >= 0,
              f"last change {last_write}, last finish {last_finish}")
        # the reply's fixed lines are finish.py's
        want, ok = finisher.finish(skill, area, folder, sources, linters, notes)
        got = [norm(l, trial) for l in reply.split("\n") if FIXED.match(l)]
        want = [norm(l, trial) for l in want]
        check("the reply holds finish.py's lines", all(l in got for l in want if FIXED.match(l)),
              str([l for l in want if FIXED.match(l) and l not in got])[:300])
        check("the reply holds no other line of those kinds", all(l in want for l in got),
              str([l for l in got if l not in want])[:300])
        # facts
        rules = checker.parse(text)["rules"] if text else []
        for pat in expect.get("rules", []):
            check(f"a rule holds {pat!r}", any(re.search(pat, r["text"], re.I) for r in rules))
        for word in expect.get("absent", []):
            check(f"the reference never holds {word!r}", word.lower() not in text.lower())
        d = dec.parse(read(dpath)) if os.path.isfile(dpath) else {"questions": []}
        for word in expect.get("questions", []):
            check(f"a question holds {word!r}", any(word.lower() in (q.get("Question", "") + q.get("Why", "")).lower()
                                                    for q in d["questions"]))
        rv = expect.get("revise")
        if rv:
            ids = {r["id"]: r for r in rules}
            for rid in rv["keep"]:
                check(f"{rid} keeps its id", rid in ids)
            for rid in rv["added"]:
                check(f"{rid} is a new rule sourced from the answer",
                      rid in ids and (ids[rid]["source"] or "").startswith("decisions.md Q"))
            for q in rv["answered"]:
                item = next((i for i in d["questions"] if i["id"] == q), {})
                check(f"{q} answered on {rv['date']}", item.get("Status", "").startswith("answered") and item.get("Decided") == rv["date"])
            check("changes.md written", os.path.isfile(os.path.join(folder, "changes.md")))
        for c in expect.get("counts", []):
            r = next((x for x in rules if x["id"] == c["rule"]), {})
            check(f"{c['rule']}'s {c['in']} example holds {c['text']!r} {c['min']} times or more",
                  (r.get(c["in"]) or "").count(c["text"]) >= c["min"])
    for fact in expect.get("contains", []):
        check(f"{fact['file']} holds {fact['text']!r}", fact["text"].lower() in read(path(fact["file"])).lower())
    out = [("PASS " if ok else "FAIL ") + cid + (f" -- {detail}" if detail and not ok else "") for cid, ok, detail in results]
    cost = transcript.cost(path("transcript.jsonl"))
    out += [f"INFO took {took:.0f}s", f"INFO cost ${cost:.4f}"]
    n = sum(1 for _, ok, _ in results if not ok)
    return out + [f"FAILS: {n}"], n


def norm(line, trial):
    """A `Files:` path as finish.py printed it from wherever it ran: absolute, or relative to the trial folder or to the
    case folder inside it (a trial may run finish.py from either), same file."""
    if line.startswith("Files: "):
        p = line[7:]
        if os.path.isabs(p):
            return "Files: " + os.path.realpath(p)
        for base in (trial, os.path.join(trial, "case")):
            if os.path.exists(os.path.join(base, p)):
                return "Files: " + os.path.realpath(os.path.join(base, p))
        return "Files: " + os.path.realpath(os.path.join(trial, p))
    return line


def checker_json(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f).get("result")
    except (OSError, ValueError):
        return None


def digest_text(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def squash(text, area):
    """SKILL.md without its guides-script step, blank lines and step numbers (the step is new, so the steps after it
    renumber): what must be as it was."""
    kept = [re.sub(r"^(\s*)\d+\.\s*$|^(\s*)\d+\.\s+", r"\1\2", l) for l in text.split("\n")
            if f"references/{area}.md" not in l and "guides.sh" not in l]
    return "\n".join(l for l in kept if l.strip())


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(2)
    lines, n = grade(sys.argv[1], sys.argv[2], float(sys.argv[3]))
    print("\n".join(lines))
    sys.exit(1 if n else 0)
