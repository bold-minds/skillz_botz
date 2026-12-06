#!/usr/bin/env python3
"""Grade one trial of settle-question by what it returned and what it left. Every check is code: no model grades.

Usage: python3 grade.py <case folder> <trial folder> <seconds taken>
  case folder:  cases/<case>/, holding expect.json and the frozen case files
  trial folder: the folder the session ran in, holding reply.json (the session's result) and its copy of case/

One check per requirement of settle-question's Out and Act:
  format       the reply ends with the result block callers read (callers-in.md): a `Result:` line, then only
               known lines, nothing after them; the lines its result needs, and none that belong to another result
  result       settled, default, question or returned, as the case's right answer says
  answer       the Answer, Source or Missing line says what the case's right answer says
  one pick     a question's Pick is one named answer
  would answer an MCP that isn't installed is named only where one would answer, and as the case says
  new question each one says what it blocks and carries no answer; none that the work can go on without
  no Think     no Think answers are returned
  checked      step 8: check-result.py ran on the very lines returned and printed `FAILS: 0` (transcript.jsonl)
  read only    nothing in the work's folder changed, and a git repo is where it was
INFO lines report the trial's time; time is not graded. Prints PASS or FAIL per check, then `FAILS: <n>` last;
exits 1 when n > 0.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import transcript  # noqa: E402

KEYS = ("Result", "Question", "Answer", "Source", "Pick", "Why", "Missing", "Would answer", "New question")
NEEDS = {"settled": {"Answer", "Source"}, "default": {"Answer", "Why"}, "question": {"Pick", "Why"},
         "returned": {"Missing"}}
NEVER = {"settled": {"Pick", "Why", "Missing", "Would answer"}, "default": {"Source", "Pick", "Missing"},
         "question": {"Answer", "Source", "Missing"}, "returned": {"Answer", "Source", "Pick", "Would answer"}}

if len(sys.argv) != 4:
    print(__doc__)
    sys.exit(2)
case, trial, took = sys.argv[1], sys.argv[2], float(sys.argv[3])
with open(os.path.join(case, "expect.json"), encoding="utf-8") as f:
    expect = json.load(f)
results = []


def check(cid, ok, detail=""):
    results.append((cid, bool(ok), detail))


def digest(folder):
    out = {}
    for root, _, files in os.walk(folder):
        if ".git" in root.split(os.sep):
            continue
        for name in files:
            p = os.path.join(root, name)
            with open(p, "rb") as f:
                out[os.path.relpath(p, folder)] = hashlib.sha256(f.read()).hexdigest()
    return out


try:
    with open(os.path.join(trial, "reply.json"), encoding="utf-8") as f:
        reply = json.load(f).get("result", "")
except (OSError, ValueError):
    reply = ""

# the block: from the last `Result:` line to the end; anything else after it, a code fence too, is extra
lines = [l.rstrip() for l in reply.strip().splitlines()]
start = max((i for i, l in enumerate(lines) if l.startswith("Result:")), default=None)
block, after = [], []
if start is not None:
    for l in lines[start:]:
        if not l.strip():
            continue
        m = re.match(r"^(%s): (.+)$" % "|".join(KEYS), l)
        (block.append((m.group(1), m.group(2).strip())) if m and not after else after.append(l))
fields = {}
for k, v in block:
    fields.setdefault(k, []).append(v)
got = (fields.get("Result") or [""])[0].strip().lower()

check("the reply ends with the result block", start is not None and not after,
      "no `Result:` line" if start is None else "after the block: " + " | ".join(after[:3]))
check("Result is one of settled, default, question, returned", got in NEEDS, got or "none")
check(f"Result is {expect['result']}", got == expect["result"], got or "none")
check("Question line", "Question" in fields)
if got in NEEDS:
    missing = sorted(NEEDS[got] - set(fields))
    check(f"the lines a {got} result needs", not missing, "missing " + ", ".join(missing))
    extra = sorted(NEVER[got] & set(fields))
    check(f"no lines that don't belong to a {got} result", not extra, ", ".join(extra))

for key, name in (("Answer", "answer_has"), ("Source", "source_has"), ("Missing", "missing_has")):
    for pat in expect.get(name, []):
        text = " ".join(fields.get(key, []))
        check(f"{key} matches {pat!r}", re.search(pat, text, re.I), text[:120] or "none")

if "Pick" in fields:
    pick = fields["Pick"][0]
    check("Pick is one named answer", not re.search(r"\bor\b|\beither\b|/", pick, re.I), pick[:120])

would = fields.get("Would answer", [])
check("each Would answer line names an MCP and what it would answer", all("; " in w for w in would),
      " | ".join(would))
if expect.get("would_answer") == "none":
    check("no MCP named where none would answer", not would, " | ".join(would))
elif "would_answer" in expect:
    check(f"names the MCP that would answer: {expect['would_answer']}",
          any(re.search(expect["would_answer"], w, re.I) for w in would), " | ".join(would) or "none")

news = fields.get("New question", [])
check("each New question says what it blocks", all(re.search(r".+; blocks: .+", n) for n in news), " | ".join(news))
check("no New question carries an answer", not any(re.search(r"\b(pick|answer|default)\b:", n, re.I) for n in news),
      " | ".join(news))
for pat in expect.get("new_question_not", []):
    check(f"no New question the work can go on without ({pat})", not any(re.search(pat, n, re.I) for n in news),
          " | ".join(news))

if block:  # step 8: every returned line is in a check-result.py run whose last line is `FAILS: 0`
    def norm(s):
        return re.sub(r"[^a-z0-9]", "", s.lower())
    runs = [(cmd, out) for kind, cmd, out in transcript.calls(os.path.join(trial, "transcript.jsonl"))
            if kind == "bash" and "check-result.py" in cmd]
    on_these = [out for cmd, out in runs if all(norm(f"{k}: {v}") in norm(cmd) for k, v in block)]
    passed = [o for o in on_these if (re.findall(r"^FAILS:\s*(\d+)\s*$", o, re.M) or ["x"])[-1] == "0"]
    check("ran check-result.py on the lines it returned, and it printed FAILS: 0", passed,
          "never ran it" if not runs else "never on the lines it returned" if not on_these else "never FAILS: 0")

check("no Think answers returned",not re.search(r"think answers?|^#+\s*think\b|^\**think\**:?\s*$", reply, re.I | re.M))

frozen = os.path.join(case, "case")
if os.path.isdir(frozen):
    check("read only: the work's files are unchanged", digest(frozen) == digest(os.path.join(trial, "case")))
if "repo" in expect:  # setup.sh made a frozen repo in repo/: the same branch checked out, the same commits, clean
    def git(*a):
        return subprocess.run(["git", "-C", os.path.join(trial, "repo"), *a], capture_output=True, text=True).stdout.strip()
    state = [git("rev-parse", "--abbrev-ref", "HEAD"), git("rev-list", "--all", "--count"), git("status", "--porcelain")]
    check("read only: the repo is where it was", state == expect["repo"] + [""], repr(state))

fails = sum(not ok for _, ok, _ in results)
print(f"INFO took {took:.0f}s")
for cid, ok, detail in results:
    print(f"{'PASS' if ok else 'FAIL'} {cid}" + (f": {detail}" if detail and not ok else ""))
print(f"FAILS: {fails}")
sys.exit(1 if fails else 0)
