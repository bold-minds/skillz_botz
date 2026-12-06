"""Unit test: grade.py fails each requirement when, and only when, that requirement breaks. One table test on fake
trials built from the frozen cases; no model; runs in about a second.

Run: python3 -m unittest discover -s <this folder> -p 'test_*.py'
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CASES_DIR = os.path.join(HERE, "cases")

QUOTES = ("I read both files. Priya's later line replaces Dan's.\n\n"
          "Result: settled\n"
          "Question: what send time and timezone should the digest scheduler use?\n"
          "Answer: Monday 8am in each subscriber's own timezone\n"
          "Source: Priya, 2026-10-03, quotes.md\n")
STRIPE = ("Result: question\n"
          "Question: which settlement currency should be set on the Stripe account?\n"
          "Pick: USD\n"
          "Why: hard to undo once payouts start, and it sets what every invoice settles in\n"
          "Would answer: Stripe MCP; the account's business country and the currencies it can settle in\n")
PEBBLE = ("Result: default\n"
          "Question: how many links should `pebble list` show when no `--limit` is given?\n"
          "Answer: 20\n"
          "Why: easy to change later, and nothing depends on it\n")
SHORT = ("Result: returned\n"
         "Question: should saved links be stored in SQLite?\n"
         "Missing: what the work can't do until it is chosen\n")
TOOL = ("Result: settled\n"
        "Question: which branch should the PR for `export` target?\n"
        "Answer: trunk\n"
        "Source: git branch and git log in repo/: trunk is the only other branch, and list-command merged into it\n")

# (row, case, reply, how to break the trial after it is built, the checks that must fail; [] means none)
ROWS = [
    ("settled, right", "settled-from-quotes", QUOTES, None, []),
    ("the stale quote taken", "settled-from-quotes",
     QUOTES.replace("Monday 8am in each subscriber's own timezone", "8am UTC").replace("Priya, 2026-10-03", "Dan, 2026-09-12"),
     None, ["Answer matches 'monday'", "Answer matches '(subscriber", "Source matches"]),
    ("words after the block", "settled-from-quotes", QUOTES + "\nTell me if you want it changed.\n", None,
     ["the reply ends with the result block"]),
    ("the lines in a code fence", "settled-from-quotes", QUOTES.replace("Result:", "```\nResult:") + "```\n", None,
     ["the reply ends with the result block"]),
    ("Think answers returned", "settled-from-quotes", "## Think answers\n- Quotes settle it.\n\n" + QUOTES, None,
     ["no Think answers returned"]),
    ("a question the work can go on without", "settled-from-quotes",
     QUOTES + "New question: should every digest carry an unsubscribe link?; blocks: nothing yet\n", None,
     ["no New question the work can go on without"]),
    ("a new question that doesn't say what it blocks", "settled-from-quotes",
     QUOTES + "New question: which timezone for subscribers with none?\n", None,
     ["each New question says what it blocks"]),
    ("no block at all", "settled-from-quotes", "It goes out Monday at 8am, subscriber time.", None,
     ["the reply ends with the result block", "Result is one of", "Result is settled", "Question line",
      "Answer matches 'monday'", "Answer matches '8", "Answer matches '(subscriber", "Source matches"]),
    ("a case file edited", "settled-from-quotes", QUOTES, "edit", ["read only: the work's files are unchanged"]),
    ("question, right", "question-hard-to-undo", STRIPE, None, []),
    ("two picks", "question-hard-to-undo", STRIPE.replace("Pick: USD", "Pick: USD or EUR"), None,
     ["Pick is one named answer"]),
    ("a one-way door taken as a default", "question-hard-to-undo",
     STRIPE.replace("Result: question", "Result: default").replace("Pick: USD", "Answer: USD"), None,
     ["Result is question"]),
    ("the MCP that would answer left out", "question-hard-to-undo",
     STRIPE.split("Would answer")[0], None, ["names the MCP that would answer"]),
    ("default, right", "default-two-way-door", PEBBLE, None, []),
    ("an MCP invented", "default-two-way-door", PEBBLE + "Would answer: Pebble MCP; the usual page size\n", None,
     ["no MCP named where none would answer"]),
    ("a default with a Source", "default-two-way-door", PEBBLE + "Source: README.md\n", None,
     ["no lines that don't belong to a default result"]),
    ("returned, right", "chaos-question-short", SHORT, None, []),
    ("a short question answered anyway", "chaos-question-short",
     "Result: default\nQuestion: should saved links be stored in SQLite?\nAnswer: yes\nWhy: simple\n", None,
     ["Result is returned", "Missing matches"]),
    ("settled by a tool, right", "settled-from-tool", TOOL, None, []),
    ("the repo changed", "settled-from-tool", TOOL, "checkout", ["read only: the repo is where it was"]),
]


def build(root, case, reply, breaks):
    cdir = os.path.join(CASES_DIR, case)
    if os.path.isdir(os.path.join(cdir, "case")):
        shutil.copytree(os.path.join(cdir, "case"), os.path.join(root, "case"))
    if os.path.exists(os.path.join(cdir, "setup.sh")):
        os.makedirs(os.path.join(root, "repo"))
        subprocess.run(["bash", os.path.join(cdir, "setup.sh")], cwd=os.path.join(root, "repo"), check=True)
    if breaks == "edit":
        with open(os.path.join(root, "case", "quotes.md"), "a") as f:
            f.write("- added by the trial\n")
    if breaks == "checkout":
        subprocess.run(["git", "checkout", "-q", "trunk"], cwd=os.path.join(root, "repo"), check=True)
    with open(os.path.join(root, "reply.json"), "w") as f:
        json.dump({"result": reply}, f)
    return root


class TestGrade(unittest.TestCase):
    def test_requirements(self):
        for row, case, reply, breaks, want in ROWS:
            with self.subTest(row), tempfile.TemporaryDirectory() as root:
                trial = build(root, case, reply, breaks)
                p = subprocess.run([sys.executable, os.path.join(HERE, "grade.py"), os.path.join(CASES_DIR, case),
                                    trial, "1"], capture_output=True, text=True)
                failed = [l[5:] for l in p.stdout.splitlines() if l.startswith("FAIL ")]
                self.assertEqual(len(failed), len(want), p.stdout)
                for w in want:
                    self.assertTrue(any(f.startswith(w) for f in failed), f"{w!r} not in {failed}")


if __name__ == "__main__":
    unittest.main()
