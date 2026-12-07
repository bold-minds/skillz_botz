"""Unit test: check-skill.py, one table test, one row per rule. No model; runs in well under a second.

Run: python3 -m unittest discover -s <this folder> -p 'test_*.py'
"""
import importlib.util
import os
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("check_skill", os.path.join(HERE, "..", "scripts", "check-skill.py"))
check_skill = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_skill)

GOOD = """---
name: total-expenses
description: Total a CSV of expenses by category into one line per category, largest first. Use whenever expenses are to be totalled by category.
---

# Total expenses

## In
- The expenses: a CSV with a category and an amount on each row.

## Out
- `totals.md`: one line per category, `- <category>: <total>`, largest first.

## Think
- Does every row have a category and an amount?

## Act
1. Check the input against `## In`. If it is missing or falls short, return exactly what it must contain.
2. Sum the amounts per category.
3. Write `totals.md`, largest first.
"""
CHECK_SCRIPT = 'print("FAILS: 0")\n'


def build(root, skill=GOOD, name="total-expenses", extra=None, script=CHECK_SCRIPT):
    folder = os.path.join(root, name)
    os.makedirs(os.path.join(folder, "scripts"))
    with open(os.path.join(folder, "SKILL.md"), "w") as f:
        f.write(skill)
    with open(os.path.join(folder, "scripts", "check-totals.py"), "w") as f:
        f.write(script)
    for rel, body in (extra or {}).items():
        os.makedirs(os.path.dirname(os.path.join(folder, rel)), exist_ok=True)
        with open(os.path.join(folder, rel), "w") as f:
            f.write(body)
    return folder


# (case, how to build it, a word the one expected fail must hold); None: no fails
CASES = [
    ("good skill", {}, None),
    ("good skill beside a case of its own", {"extra": {"tests/cases/office/case/said.md": '# What people said about Harbour Office\n- "Split the taxi fares by team"\n'}}, None),
    ("a case's app name in SKILL.md", {"skill": GOOD.replace("2. Sum the amounts", "2. As for Harbour Office, sum the amounts"),
                                      "extra": {"tests/cases/office/case/said.md": "# What people said about Harbour Office\n"}}, "from a test case"),
    ("a case's quoted phrase in SKILL.md", {"skill": GOOD.replace("3. Write", "3. Split the taxi fares by team, then write"),
                                           "extra": {"tests/cases/office/case/said.md": '- "Split the taxi fares by team"\n'}}, "from a test case"),
    ("a phrase the contract gives as form wording", {"skill": GOOD.replace("3. Write", "3. Under Largest First, write"),
                                                    "extra": {"tests/cases/office/case/totals.md": "## Largest First\n",
                                                              "tests/contract.md": "# contract\n\nfrom the office case\n\n## Writes\n- `## Largest First`\n"}}, None),
    ("name isn't the folder's", {"name": "sum-expenses"}, "folder's name"),
    ("name isn't action-object", {"skill": GOOD.replace("name: total-expenses", "name: totals"), "name": "totals"}, "two words"),
    ("no description", {"skill": GOOD.replace("description: Total a CSV", "descr: Total a CSV")}, "description"),
    ("sections out of order", {"skill": GOOD.replace("## Think", "## Thinking")}, "sections"),
    ("first step doesn't check inputs", {"skill": GOOD.replace("1. Check the input against `## In`.", "1. Read the CSV.")}, "first step"),
    ("returns Think answers", {"skill": GOOD.replace("largest first.\n\n## Think", "largest first.\n- This skill's Think answers.\n\n## Think")}, "Think answers"),
    ("names check-work", {"skill": GOOD + "4. Run check-work on the totals.\n"}, "check-work"),
    ("keeps graded cases", {"extra": {"evals/case.yaml": "name: x"}}, "evals/"),
    ("check script without FAILS", {"script": "print('ok')\n"}, "FAILS:"),
]


class TestCheckSkill(unittest.TestCase):
    def test_rules(self):
        for case, kw, want in CASES:
            with self.subTest(case), tempfile.TemporaryDirectory() as root:
                fails = check_skill.check(build(root, **kw))
                if want is None:
                    self.assertEqual(fails, [])
                else:
                    self.assertEqual(len(fails), 1, fails)
                    self.assertIn(want, fails[0])


if __name__ == "__main__":
    unittest.main()
