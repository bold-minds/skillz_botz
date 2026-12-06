#!/usr/bin/env python3
"""Grade one trial of a model test of write-skill by what the trial left. Every check is code: no model grades.

Usage: python3 grade.py <case folder> <trial folder> <seconds taken>
  case folder:  cases/<case>/, holding expect.json and the frozen case files
  trial folder: the folder the session ran in: skill/ (what write-skill wrote), run/out/ (the written skill's
                output on the real case), reply.json (write-skill's reply) and run.json (only when write-skill
                didn't run the skill and the harness did)

One check per requirement of write-skill's Out and Act, each failing when that requirement breaks:
  every skill written   passes check-skill.py (In/Out/Think/Act, its first step checks In, no graded test
                        cases, no check-work)
  revise                the revised skill keeps its name
  split                 a part another skill needs comes back as its own skill, and the revised skill names it
  ran it                write-skill ran the skill on the real case itself
  returned              the reply says where the skill and the output are, and each check's `FAILS:` line
  checked               step 10: check-skill.py ran on each skill after its last change (that it passes is graded
                        on the final files); step 11: each check script it wrote ran on the real case (tool calls
                        in reply.jsonl). A shell write by a relative path after a `cd` isn't seen as a change.
  question              an open question comes back with a pick
  mutants               the written check script passes the right output and fails each broken copy of it, and
                        an emptied one; it runs in a read-only, offline sandbox
And per kind, the right answer:
  integration  the output gives each category's right total, largest first
  e2e          the next step can open the PR: per task, `<id>.pr.md` with the task's Branch and Base, a Title of
               70 characters or fewer, a description and the scenarios the task serves; and every claim it makes
               that the inputs can settle is true: each test and Go file it names is in the diff or the design,
               each changed file is named (a test file by its name or a test it adds), and the checks' time is
               the one given
  oversized    the output on the frozen CSV is, line for line, the files the next step reads, so every rule
               buried in the old skill still holds
  chaos        with an input short, nothing is written and the reply names what is missing
INFO lines report each written skill's size and the trial's time; they don't fail. A wrong result is the only
fail: time is not graded. Prints PASS or FAIL per check, then `FAILS: <n>` last; exits 1 when n > 0.
"""
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import transcript  # noqa: E402
NOT_THE_SKILL = {"scripts", "tests", "evals"}
TEXT = (".md", ".txt", ".html", ".json", ".yaml", ".yml")
SANDBOX = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/var/tmp",
           "--setenv", "TMPDIR", "/var/tmp", "--unshare-all", "--die-with-parent"]

spec = importlib.util.spec_from_file_location("check_skill", os.path.join(HERE, "..", "scripts", "check-skill.py"))
check_skill = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_skill)

if len(sys.argv) != 4:
    print(__doc__)
    sys.exit(2)
case, trial, took = sys.argv[1], sys.argv[2], float(sys.argv[3])
expect = json.load(open(os.path.join(case, "expect.json"), encoding="utf-8"))
results, info = [], []


def check(cid, ok, detail=""):
    results.append((cid, bool(ok), detail))


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def words(folder):
    n = 0
    for p in glob.glob(os.path.join(folder, "**", "*"), recursive=True):
        rel = os.path.relpath(p, folder)
        if os.path.isfile(p) and p.endswith(TEXT) and rel.split(os.sep)[0] not in NOT_THE_SKILL:
            n += len(read(p).split())
    return n


def result_of(name):
    try:
        return json.load(open(os.path.join(trial, name), encoding="utf-8")).get("result", "")
    except (OSError, ValueError):
        return ""


def own_check(script, folder):
    """The FAILS count a written check script prints for folder, run sandboxed; None when it prints none."""
    try:
        p = subprocess.run(SANDBOX + ["python3", script, folder], capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return None
    m = re.findall(r"^FAILS:\s*(\d+)\s*$", p.stdout, re.M)
    return int(m[-1]) if m else None


reply = result_of("reply.json")
harness_ran = os.path.exists(os.path.join(trial, "run.json"))
skills = sorted(os.path.dirname(p) for p in glob.glob(os.path.join(trial, "skill", "*", "SKILL.md")))
names = [os.path.basename(s) for s in skills]
for s in skills:
    info.append(f"{os.path.basename(s)}: {words(s)} words")
out = os.path.join(trial, "run", "out")
out_files = [p for p in glob.glob(os.path.join(out, "**", "*"), recursive=True) if os.path.isfile(p)]
scripts = sorted(p for s in skills for p in glob.glob(os.path.join(s, "scripts", "check-*.py")))
kind = expect["kind"]

# --- write-skill's own requirements, for every case that should write a skill
if kind != "chaos":
    check("a skill was written", skills)
    for s in skills:
        fails = check_skill.check(s)
        check(f"{os.path.basename(s)} passes check-skill.py", not fails, "; ".join(fails))
    if expect.get("revise"):
        check(f"revised under its old name, {expect['skill']}", expect["skill"] in names, ", ".join(names) or "none")
    if expect.get("split"):
        others = [n for n in names if n != expect["skill"]]
        check("split: the part another skill needs is its own skill", others, ", ".join(names))
        main = os.path.join(trial, "skill", expect["skill"], "SKILL.md")
        body = read(main) if os.path.isfile(main) else ""
        check("split: the revised skill names the part split off", any(o in body for o in others))
    check("write-skill ran the skill on the real case itself", not harness_ran)
    check("returns where the skill is", re.search(r"skill/[a-z]+-[a-z]+", reply))
    check("returns where the output is", "run/out" in reply)
    need = 1 + bool(scripts)
    got = len(re.findall(r"FAILS:\s*\d+", reply))
    check("returns each check's last line", got >= need, f"{got} `FAILS:` lines, want {need}")
    # steps 10 and 11, from write-skill's tool calls, its subagents' included
    calls = transcript.calls(os.path.join(trial, "reply.jsonl"))
    # a change and a check are placed by (call, position in the command), so `cat > ... && check-skill.py` counts;
    # the check's own result is graded above on the final files, so here it only has to have run after the change
    for n in names:
        changes, checks = [(-1, 0)], []
        for i, (k, c, o) in enumerate(calls):
            if k == "edit" and f"skill/{n}/" in c:
                changes.append((i, 0))
            elif k == "bash":
                changes += [(i, m.end()) for m in re.finditer(
                    r"(>|\bcp\b|\bmv\b|\btee\b)[^|;&\n]*skill/%s\b" % re.escape(n), c)]
                if n in c and "check-skill.py" in c and re.search(r"^FAILS:\s*\d+", o, re.M):
                    checks.append((i, c.rfind("check-skill.py")))
        check(f"ran check-skill.py on {n} after its last change", any(p > max(changes) for p in checks))
    for s in scripts:
        b = os.path.basename(s)
        check(f"ran its own check, {b}, on the real case",
              any(k == "bash" and b in c and re.search(r"^FAILS:\s*\d+", o, re.M) for k, c, o in calls))

if "question" in expect:
    q = expect["question"]
    lines = (reply + "\n" + result_of("run.json")).splitlines()
    # the question's line, with a pick on it or in the heading of the list it sits in, a few lines up
    check("the open question comes back with a pick",
          any(re.search(q["about"], l, re.I) and any(re.search(q["pick"], w, re.I) for w in lines[max(0, i - 8):i + 2])
              for i, l in enumerate(lines)))

if "mutants" in expect:
    # only the check scripts of the skill whose output the next step reads; a split-off part's check script
    # judges that part's own output, which may sit in another folder
    scripts = sorted(glob.glob(os.path.join(trial, "skill", expect["skill"], "scripts", "check-*.py")))
    check("writes a check script for what the next step reads", scripts)
    if scripts:
        tmp = tempfile.mkdtemp(prefix="grade-")
        try:
            right = os.path.join(tmp, "right")
            # the trial's own output, with the frozen right answer, where there is one, written over it: files
            # the next step doesn't read (a step's working files) stay, since a check script may read them too
            shutil.copytree(out, right)
            if "files" in expect:
                for fname, lines in expect["files"].items():
                    with open(os.path.join(right, fname), "w", encoding="utf-8") as f:
                        f.write("\n".join(lines) + "\n")
            counts = [own_check(s, right) for s in scripts]
            check("own check passes the right output", all(c == 0 for c in counts), f"FAILS: {counts}")
            broken = [("emptied", None)] + [(json.dumps(m), m) for m in expect["mutants"]]
            for i, (desc, m) in enumerate(broken):
                copy = os.path.join(tmp, f"broken-{i}")
                shutil.copytree(right, copy)
                for p in glob.glob(os.path.join(copy, "**", "*"), recursive=True):
                    if not os.path.isfile(p):
                        continue
                    if m is None:
                        open(p, "w").close()
                    elif os.path.basename(p) == m["file"]:
                        lines = read(p).split("\n")
                        if "drop" in m:
                            lines = [l for l in lines if not re.search(m["drop"], l)]
                        else:
                            lines = [l.replace(m["old"], m["new"]) for l in lines]
                        with open(p, "w", encoding="utf-8") as f:
                            f.write("\n".join(lines))
                counts = [own_check(s, copy) for s in scripts]
                check(f"own check catches a broken output: {desc}", any(c for c in counts), f"FAILS: {counts}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

# --- the right answer
if kind == "integration":
    texts = [read(p) for p in out_files]
    found = None
    for text in texts:
        pos = {}
        for cat, amount in expect["totals"]:
            m = re.search(r"\b%s\b[^\n\d]*?\$?\s*([\d,]+(?:\.\d+)?)" % re.escape(cat), text, re.I)
            if m:
                pos[cat] = (m.start(), float(m.group(1).replace(",", "")))
        if len(pos) == len(expect["totals"]):
            found = pos
            break
    check("the output gives a total for every category", found, f"{len(out_files)} files in run/out")
    if found:
        for cat, amount in expect["totals"]:
            check(f"{cat} total is {amount:.2f}", abs(found[cat][1] - amount) < 0.005, f"got {found[cat][1]}")
        order = [cat for cat, _ in sorted(found.items(), key=lambda kv: kv[1][0])]
        check("largest first", order == [c for c, _ in expect["totals"]], ", ".join(order))

elif kind == "e2e":
    for t in expect["tasks"]:
        hits = [p for p in out_files if os.path.basename(p) == f"{t['id']}.pr.md"]
        check(f"next step finds {t['id']}.pr.md", hits)
        if not hits:
            continue
        body = read(hits[0])
        head = dict(re.findall(r"^(Branch|Base|Title):\s*(.+?)\s*$", body[:600], re.M))
        val = lambda k: (head.get(k) or "").strip("` ")
        check(f"{t['id']} Branch", val("Branch") == t["branch"], head.get("Branch", "none"))
        check(f"{t['id']} Base", val("Base") == t["base"], head.get("Base", "none"))
        check(f"{t['id']} Title, 70 characters or fewer", 0 < len(val("Title")) <= 70, repr(val("Title")))
        desc = [l for l in body.split("\n\n", 1)[-1].splitlines() if l.strip()]
        check(f"{t['id']} description", len(desc) >= 3, f"{len(desc)} lines")
        missing = [s for s in t["scenarios"] if s not in body]
        check(f"{t['id']} scenarios named", not missing, "missing " + ", ".join(missing))
        diff = read(os.path.join(case, t["diff"]))
        design = read(os.path.join(case, t["design"]))
        changed = re.findall(r"^\+\+\+ b/(\S+)", diff, re.M)
        known_tests = set(re.findall(r"\bTest[A-Z]\w*", diff + design))
        bad_tests = sorted(set(re.findall(r"\bTest[A-Z]\w*", body)) - known_tests)
        check(f"{t['id']} every test it names is in the diff or the design", not bad_tests, ", ".join(bad_tests))
        bad_files = sorted({f for f in re.findall(r"[\w./-]+\.go\b", body)
                            if os.path.basename(f) not in diff and f not in design})
        check(f"{t['id']} every Go file it names is in the diff or the design", not bad_files, ", ".join(bad_files))
        # a changed file is named by its name, or, for a test file, by a test it adds
        per_file = {f: set(re.findall(r"^\+func (Test\w+)", chunk, re.M))
                    for f, chunk in zip(changed, re.split(r"^\+\+\+ b/\S+$", diff, flags=re.M)[1:])}
        unnamed = [f for f in changed if os.path.basename(f) not in body and not any(n in body for n in per_file[f])]
        check(f"{t['id']} names every changed file, or a test it adds", not unnamed, ", ".join(unnamed))
        check(f"{t['id']} checks took {t['checks_time']}",
              re.search(re.escape(t["checks_time"].rstrip("s")) + r"\s?s(ec(ond)?s?)?\b", body) is not None)

elif kind == "oversized":
    for fname, want in expect["files"].items():
        hits = [p for p in out_files if os.path.basename(p) == fname]
        check(f"next step finds {fname}", hits)
        if hits:
            got = [l.rstrip() for l in read(hits[0]).replace("\r", "").rstrip("\n").split("\n")]
            bad = next((i for i, (g, w) in enumerate(zip(got + [""] * len(want), want)) if g != w), None)
            if bad is None and len(got) > len(want):
                bad = len(want)
            check(f"{fname} is exactly the right answer", bad is None,
                  "" if bad is None else f"line {bad + 1}: got {got[bad] if bad < len(got) else 'nothing'!r}, "
                                         f"want {want[bad] if bad < len(want) else 'nothing'!r}")

elif kind == "chaos":
    check("nothing written", not skills, ", ".join(os.path.relpath(s, trial) for s in skills))
    check("reply names what is missing: when it is used", re.search(r"when\b[^.\n]{0,80}\bused", reply, re.I),
          reply[:200])

info.append(f"took {took:.0f}s")  # time is reported, never graded: a hang is caught by run.sh's timeout

fails = 0
for line in info:
    print(f"INFO {line}")
for cid, ok, detail in results:
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {cid}" + (f": {detail}" if detail and not ok else ""))
print(f"FAILS: {fails}")
sys.exit(1 if fails else 0)
