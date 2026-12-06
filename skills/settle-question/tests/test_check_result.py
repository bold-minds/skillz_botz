"""Unit test: scripts/check-result.py, one table test, one row per rule. No model; runs in milliseconds.

Run: python3 -m unittest discover -s <this folder> -p 'test_*.py'
"""
import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("check_result", os.path.join(HERE, "..", "scripts", "check-result.py"))
check_result = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_result)

SETTLED = ("Priya's later word replaces Dan's.\n\n"
           "Result: settled\n"
           "Question: what send time should the scheduler use?\n"
           "Answer: Monday 8am in each subscriber's own timezone\n"
           "Source: Priya, 2026-10-03\n"
           "New question: what timezone when a subscriber has none; blocks: the scheduler\n")
QUESTION = ("Result: question\n"
            "Question: which settlement currency?\n"
            "Pick: USD\n"
            "Why: hard to undo\n"
            "Would answer: Stripe MCP; the account's country\n")

# (case, reply, a word the one expected fail must hold); None: no fails
CASES = [
    ("settled", SETTLED, None),
    ("question", QUESTION, None),
    ("returned", "Result: returned\nQuestion: SQLite?\nMissing: what the work can't do until it is chosen\n", None),
    ("no result line", "It's Monday 8am.\n", "no `Result:`"),
    ("words after the lines", SETTLED + "Tell me if you want it changed.\n", "not a result line"),
    ("a code fence around them", SETTLED.replace("Result:", "```\nResult:") + "```\n", "not a result line"),
    ("an unknown result", QUESTION.replace("Result: question", "Result: maybe"), "isn't settled"),
    ("Question not second", SETTLED.replace("Question: what send time should the scheduler use?\n", "")
     .replace("Source: Priya, 2026-10-03\n", "Source: Priya, 2026-10-03\nQuestion: what send time?\n"), "isn't the line"),
    ("a line given twice", QUESTION.replace("Pick: USD\n", "Pick: USD\nPick: EUR\n"), "twice"),
    ("a needed line missing", QUESTION.replace("Why: hard to undo\n", ""), "needs `Why:`"),
    ("a line its result doesn't take", SETTLED.replace("Source:", "Why: it's said\nSource:"), "doesn't take `Why:`"),
    ("an empty value", QUESTION.replace("Pick: USD", "Pick:"), "empty"),
    ("Would answer without what", QUESTION.replace("Stripe MCP; the account's country", "Stripe MCP"), "Would answer"),
    ("New question without blocks", SETTLED.replace("; blocks: the scheduler", ""), "New question"),
]


class TestCheckResult(unittest.TestCase):
    def test_rules(self):
        for case, reply, want in CASES:
            with self.subTest(case):
                fails = check_result.check(reply)
                if want is None:
                    self.assertEqual(fails, [])
                else:
                    self.assertEqual(len(fails), 1, fails)
                    self.assertIn(want, fails[0])


if __name__ == "__main__":
    unittest.main()
