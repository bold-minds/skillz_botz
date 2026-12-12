"""Unit test: grade.py fails each requirement when, and only when, that requirement breaks. One table test on
fake trials built from the frozen cases; no model; its rows graded side by side, each its own subTest.

Run: python3 -m unittest discover -s <this folder> -p 'test_*.py'
"""
import json
from concurrent.futures import ThreadPoolExecutor
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
OVERSIZED = os.path.join(HERE, "cases", "e2e-revise-oversized-skill")
INTEGRATION = os.path.join(HERE, "cases", "integration-new-skill")
with open(os.path.join(OVERSIZED, "expect.json")) as f:
    RIGHT = json.load(f)["files"]
RIGHT_TOTALS = RIGHT["totals.csv"]


def skill_md(name, body="", act_extra=""):
    return f"""---
name: {name}
description: A skill used in grade.py's tests, long enough to count as a description.
---

# {name}

## In
- The expenses: a CSV.
{body}
## Out
- The files the next step reads.

## Think
- Is every row read?

## Act
1. Check the input against `## In`.
2. Do the work.{act_extra}
"""


CHECK_REPORTS = r'''import os, re, sys
fails = []
d = sys.argv[1]
for name, head, row in (("totals.csv", "category,total", r"^[a-z ]+,-?\d+\.\d\d$"),
                        ("over-limit.csv", "date,category,amount", r"^\d{4}-\d\d-\d\d,[a-z ]+,\d+\.\d\d$")):
    p = os.path.join(d, name)
    lines = open(p).read().split("\n") if os.path.exists(p) else []
    lines = [l for l in lines if l]
    if not lines or lines[0] != head:
        fails.append(f"{name}: header")
    fails += [f"{name}: {l}" for l in lines[1:] if not re.match(row, l)]
for f in fails:
    print("FAIL", f)
print(f"FAILS: {len(fails)}")
'''
CATCHES_NOTHING = 'print("FAILS: 0")\n'
READS_WORKING_FILE = CHECK_REPORTS.replace("fails = []\n", "fails = []\nimport os.path as _p\n"
                                           "fails += [] if _p.exists(_p.join(sys.argv[1], 'kept.csv')) else ['no kept.csv']\n")
CHECKS_KEPT_ONLY = ('import os, sys\nok = os.path.exists(os.path.join(sys.argv[1], "kept.csv"))\n'
                    'print("" if ok else "FAIL no kept.csv")\nprint(f"FAILS: {0 if ok else 1}")\n')
REPLY ="Skill: skill/report-expenses/SKILL.md. Output: run/out/.\n- check-skill: FAILS: 0\n- own check: FAILS: 0\n"


def session(root, names, scripts, calls="right"):
    """reply.jsonl: write each skill, run check-skill.py on it, run each check script on run/out, as calls says."""
    seq, n = [], 0

    def add(name, inp, out=None, parent=None):
        nonlocal n
        n += 1
        seq.append({"type": "assistant", "parent_tool_use_id": parent, "message": {"content": [
            {"type": "tool_use", "id": f"t{n}", "name": name, "input": inp}]}})
        if out is not None:
            seq.append({"type": "user", "parent_tool_use_id": parent, "message": {"content": [
                {"type": "tool_result", "tool_use_id": f"t{n}", "content": out}]}})

    for s in names:
        add("Write", {"file_path": os.path.join(root, "skill", s, "SKILL.md"), "content": "..."}, "ok")
    write = f"cat > skill/{names[0]}/SKILL.md <<'EOF'\n...\nEOF"
    check = f"python3 write-skill/scripts/check-skill.py skill/{names[0]}"
    if calls == "loop":
        add("Bash", {"command": f"for s in {' '.join(names)}; do python3 write-skill/scripts/check-skill.py skill/$s;"
                                " done"}, "\n".join(["FAILS: 0"] * len(names)))
    elif calls != "no check-skill":
        for s in names:
            add("Bash", {"command": f"python3 write-skill/scripts/check-skill.py skill/{s}"}, "FAILS: 0")
    if calls == "edit after":
        add("Edit", {"file_path": os.path.join(root, "skill", names[0], "SKILL.md")}, "ok")
    if calls == "cat after":
        add("Bash", {"command": write}, "")
    if calls == "same command":
        add("Bash", {"command": f"{write}\n{check}"}, "FAILS: 0")
    if calls == "same command, check first":
        add("Bash", {"command": f"{check}\n{write}"}, "FAILS: 0")
    if calls != "no own check":
        for s in scripts:
            add("Bash", {"command": f"python3 skill/{names[0]}/scripts/{s} run/out"}, "FAILS: 0",
                parent="toolu_agent" if calls == "loop" else None)
    with open(os.path.join(root, "reply.jsonl"), "w") as f:
        f.writelines(json.dumps(d) + "\n" for d in seq)


def oversized_trial(root, names=("report-expenses", "clean-expenses"), script=CHECK_REPORTS, reply=REPLY,
                    totals=None, harness_ran=False, extra="", working_file=False, part_check=False, calls="right"):
    want = RIGHT
    for n in names:
        body = "- The `clean-expenses` skill.\n" if n == "report-expenses" and "clean-expenses" in names else ""
        os.makedirs(os.path.join(root, "skill", n, "scripts"))
        with open(os.path.join(root, "skill", n, "SKILL.md"), "w") as f:
            f.write(skill_md(n, body) + extra)
    with open(os.path.join(root, "skill", names[0], "scripts", "check-reports.py"), "w") as f:
        f.write(script)
    if part_check and len(names) > 1:  # the split-off part checks its own output, kept outside run/out
        with open(os.path.join(root, "skill", names[1], "scripts", "check-kept.py"), "w") as f:
            f.write(CHECKS_KEPT_ONLY)
    os.makedirs(os.path.join(root, "run", "out"))
    for fname, lines in want.items():
        if fname == "totals.csv" and totals:
            lines = totals
        with open(os.path.join(root, "run", "out", fname), "w") as f:
            f.write("\n".join(lines) + "\n")
    if working_file:
        with open(os.path.join(root, "run", "out", "kept.csv"), "w") as f:
            f.write("date,category,amount\n")
    with open(os.path.join(root, "reply.json"), "w") as f:
        json.dump({"result": reply}, f)
    if harness_ran:
        with open(os.path.join(root, "run.json"), "w") as f:
            json.dump({"result": ""}, f)
    session(root, names, ["check-reports.py"] + (["check-kept.py"] if part_check else []), calls)
    return root


def integration_trial(root, reply):
    os.makedirs(os.path.join(root, "skill", "total-expenses"))
    with open(os.path.join(root, "skill", "total-expenses", "SKILL.md"), "w") as f:
        f.write(skill_md("total-expenses"))
    os.makedirs(os.path.join(root, "run", "out"))
    with open(os.path.join(root, "run", "out", "totals.txt"), "w") as f:
        f.write("rent: 1200.00\ngroceries: 98.00\ntransport: 62.50\n")
    with open(os.path.join(root, "reply.json"), "w") as f:
        json.dump({"result": reply}, f)
    session(root, ["total-expenses"], [])
    return root


ASKED = ("Skill: skill/total-expenses/SKILL.md, output in run/out. check-skill: FAILS: 0\n\n"
         "- One row has a blank category. My pick: leave it out of the totals.\n")

# (case, case folder, trial builder kwargs or integration reply, the checks that must fail; [] means none)
CASES = [
    ("right in every way", OVERSIZED, {}, []),
    ("a personal purchase counted", OVERSIZED,
     {"totals": [l.replace("dining,130.00", "dining,215.00") for l in RIGHT_TOTALS]},
     ["totals.csv is exactly the right answer"]),
    ("not split", OVERSIZED, {"names": ("report-expenses",)},
     ["split: the part another skill needs", "split: the revised skill names"]),
    ("name not kept", OVERSIZED, {"names": ("expense-report", "clean-expenses")},
     ["revised under its old name", "split: the revised skill names", "writes a check script for what the next"]),
    ("fails check-skill: names check-work", OVERSIZED, {"extra": "Then load check-work.\n"},
     ["report-expenses passes check-skill.py", "clean-expenses passes check-skill.py"]),
    ("check script catches nothing", OVERSIZED, {"script": CATCHES_NOTHING},
     ["own check catches a broken output: emptied", "own check catches a broken output: {\"file\": \"totals.csv\"",
      "own check catches a broken output: {\"file\": \"over-limit.csv\""]),
    ("check script also reads a working file", OVERSIZED, {"script": READS_WORKING_FILE, "working_file": True}, []),
    ("the split-off part's check reads its own output, outside run/out", OVERSIZED, {"part_check": True}, []),
    ("harness had to run it", OVERSIZED, {"harness_ran": True}, ["write-skill ran the skill"]),
    ("return without check lines", OVERSIZED, {"reply": "Skill: skill/report-expenses. Output: run/out."},
     ["returns each check's last line"]),
    ("step 10 skipped", OVERSIZED, {"calls": "no check-skill"},
     ["ran check-skill.py on clean-expenses", "ran check-skill.py on report-expenses"]),
    ("skill edited after check-skill", OVERSIZED, {"calls": "edit after"}, ["ran check-skill.py on report-expenses"]),
    ("skill rewritten by shell after check-skill", OVERSIZED, {"calls": "cat after"},
     ["ran check-skill.py on report-expenses"]),
    ("written and checked in one command", OVERSIZED, {"calls": "same command"}, []),
    ("checked, then written, in one command", OVERSIZED, {"calls": "same command, check first"},
     ["ran check-skill.py on report-expenses"]),
    ("step 11's own check skipped", OVERSIZED, {"calls": "no own check"}, ["ran its own check, check-reports.py"]),
    ("checked in a loop, own check by a subagent", OVERSIZED, {"calls": "loop"}, []),
    ("question with a pick", INTEGRATION, ASKED, []),
    ("question under a picks heading", INTEGRATION, ASKED.split("\n\n")[0] + "\n\n**Questions, each with my pick**\n"
     "1. **A row with no category**: it's counted under `(uncategorized)`.\n", []),
    ("question never raised", INTEGRATION, ASKED.split("\n\n")[0], ["the open question comes back with a pick"]),
    ("blank row handled, never raised", INTEGRATION, ASKED.split("\n\n")[0] + "\n\nMy pick for the file name: "
     "totals.txt.\n", ["the open question comes back with a pick"]),
]


def graded(case, kw):
    """grade.py's output on a fresh trial of one row, in its own folder."""
    with tempfile.TemporaryDirectory() as root:
        trial = integration_trial(root, kw) if case == INTEGRATION else oversized_trial(root, **kw)
        return subprocess.run([sys.executable, os.path.join(HERE, "grade.py"), case, trial, "1"],
                              capture_output=True, text=True, timeout=60).stdout


class TestGrade(unittest.TestCase):
    def test_requirements(self):
        # Rows are independent, each in its own folder with grade.py in its own process: graded side by side.
        with ThreadPoolExecutor() as pool:
            pending = [pool.submit(graded, case, kw) for _, case, kw, _ in CASES]
            for (name, _, _, want), result in zip(CASES, pending):
                with self.subTest(name):
                    out = result.result()
                    failed = [l[5:] for l in out.splitlines() if l.startswith("FAIL ")]
                    self.assertEqual(len(failed), len(want), out)
                    for w in want:
                        self.assertTrue(any(f.startswith(w) for f in failed), f"{w!r} not in {failed}")


if __name__ == "__main__":
    unittest.main()
