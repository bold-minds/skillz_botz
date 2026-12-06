"""Unit test: grade.py fails each requirement when, and only when, that requirement breaks. One table test on
fake trials built from the frozen cases; no model; runs in about a second.

Run: python3 -m unittest discover -s <this folder> -p 'test_*.py'
"""
import json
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
REPLY = "Skill: skill/report-expenses/SKILL.md. Output: run/out/.\n- check-skill: FAILS: 0\n- own check: FAILS: 0\n"


def oversized_trial(root, names=("report-expenses", "clean-expenses"), script=CHECK_REPORTS, reply=REPLY,
                    totals=None, harness_ran=False, padding=0, working_file=False):
    want = RIGHT
    for n in names:
        body = "- The `clean-expenses` skill.\n" if n == "report-expenses" and "clean-expenses" in names else ""
        os.makedirs(os.path.join(root, "skill", n, "scripts"))
        with open(os.path.join(root, "skill", n, "SKILL.md"), "w") as f:
            f.write(skill_md(n, body) + "word " * padding)
    with open(os.path.join(root, "skill", names[0], "scripts", "check-reports.py"), "w") as f:
        f.write(script)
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
     ["revised under its old name", "split: the revised skill names"]),
    ("over the word limit", OVERSIZED, {"padding": 700}, ["report-expenses passes check-skill.py",
                                                         "clean-expenses passes check-skill.py"]),
    ("check script catches nothing", OVERSIZED, {"script": CATCHES_NOTHING},
     ["own check catches a broken output: emptied", "own check catches a broken output: {\"file\": \"totals.csv\"",
      "own check catches a broken output: {\"file\": \"over-limit.csv\""]),
    ("check script also reads a working file", OVERSIZED, {"script": READS_WORKING_FILE, "working_file": True}, []),
    ("harness had to run it", OVERSIZED, {"harness_ran": True}, ["write-skill ran the skill"]),
    ("return without check lines", OVERSIZED, {"reply": "Skill: skill/report-expenses. Output: run/out."},
     ["returns each check's last line"]),
    ("question with a pick", INTEGRATION, ASKED, []),
    ("question under a picks heading", INTEGRATION, ASKED.split("\n\n")[0] + "\n\n**Questions, each with my pick**\n"
     "1. **A row with no category**: it's counted under `(uncategorized)`.\n", []),
    ("question never raised", INTEGRATION, ASKED.split("\n\n")[0], ["the open question comes back with a pick"]),
    ("blank row handled, never raised", INTEGRATION, ASKED.split("\n\n")[0] + "\n\nMy pick for the file name: "
     "totals.txt.\n", ["the open question comes back with a pick"]),
]


class TestGrade(unittest.TestCase):
    def test_requirements(self):
        for name, case, kw, want in CASES:
            with self.subTest(name), tempfile.TemporaryDirectory() as root:
                trial = integration_trial(root, kw) if case == INTEGRATION else oversized_trial(root, **kw)
                p = subprocess.run([sys.executable, os.path.join(HERE, "grade.py"), case, trial, "1"],
                                   capture_output=True, text=True)
                failed = [l[5:] for l in p.stdout.splitlines() if l.startswith("FAIL ")]
                self.assertEqual(len(failed), len(want), p.stdout)
                for w in want:
                    self.assertTrue(any(f.startswith(w) for f in failed), f"{w!r} not in {failed}")


if __name__ == "__main__":
    unittest.main()
