"""Unit test: decisions.py (check, apply, page) and finish.py on the Go fixture. No model.

Run: python3 -m unittest discover -s <this folder> -p 'test_*.py'
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
FIXTURE = os.path.join(HERE, "fixtures", "go", "write-go")
CASE = os.path.join(HERE, "cases", "write-go", "case")
SOURCES = [os.path.join(CASE, "sources", "rules.md"), os.path.join(CASE, "sources", "guide.md")]
LINTERS = [os.path.join(CASE, "linters", ".golangci.yml")]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


decisions = load("decisions", os.path.join(SCRIPTS, "decisions.py"))
finish = load("finish", os.path.join(SCRIPTS, "finish.py"))

GOOD = """# Decisions: go

## Proposals

## Questions

### Q1
Question: should a test file sit in the package it tests or in an external `_test` package? rules.md says the package, guide.md says external.
Blocks: the rule on where a test file sits
Pick: in the package it tests
Why: rules.md is the owner's ruling and guide.md is only a guide
Status: open
"""


def write(p, text):
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


class Decisions(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="dec-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = os.path.join(self.dir, "decisions.md")

    def fails(self, text):
        write(self.path, text)
        return decisions.problems(decisions.parse(text))

    def test_the_form_passes(self):
        self.assertEqual(self.fails(GOOD), [])

    def test_each_form_break_fails(self):
        for what, text, said in (
                ("no title", GOOD.replace("# Decisions: go", "# Decisions"), "title"),
                ("no pick", GOOD.replace("Pick: in the package it tests\n", ""), "no `Pick:`"),
                ("two picks", GOOD.replace("Pick: in the package it tests", "Pick: in the package or external"), "one named answer"),
                ("a status the file doesn't allow", GOOD.replace("Status: open", "Status: maybe"), "isn't one the file allows"),
                ("decided with no date", GOOD.replace("Status: open", "Status: answered: in the package"), "no `Decided:`")):
            with self.subTest(what):
                self.assertTrue(any(said in f for f in self.fails(text)), what)

    def test_apply_writes_the_call_and_the_date(self):
        write(self.path, GOOD)
        d = decisions.parse(GOOD)
        self.assertEqual(decisions.apply(d, "Q1: pick\n", "December 9th, 2026"), [])
        self.assertEqual(d["questions"][0]["Status"], "answered: in the package it tests")
        self.assertEqual(d["questions"][0]["Decided"], "December 9th, 2026")
        self.assertEqual(decisions.problems(decisions.parse(decisions.render(d))), [])

    def test_apply_refuses_a_call_it_cannot_read(self):
        d = decisions.parse(GOOD)
        self.assertEqual(len(decisions.apply(d, "Q9: pick\nQ1: answer\n", "today")), 2)

    def test_page_holds_the_data_and_no_network(self):
        write(self.path, GOOD)
        out = os.path.join(self.dir, "decide.html")
        decisions.page(decisions.parse(GOOD), out)
        with open(out, encoding="utf-8") as f:
            html = f.read()
        self.assertIn("in the package it tests", html)
        self.assertNotIn("/*DATA*/", html)
        self.assertNotIn("http", html.replace("</", ""))

    def test_the_script_check_prints_fails_last(self):
        write(self.path, GOOD.replace("Status: open", "Status: maybe"))
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "decisions.py"), "check", self.path],
                           capture_output=True, text=True)
        self.assertEqual((p.returncode, p.stdout.strip().split("\n")[-1]), (1, "FAILS: 2"))


class Finish(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="fin-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.skill = os.path.join(self.dir, "write-go")
        shutil.copytree(FIXTURE, self.skill)
        self.work = os.path.join(self.dir, "work")
        os.makedirs(self.work)

    def finish(self, notes=()):
        return finish.finish(self.skill, "go", self.work, SOURCES, LINTERS, list(notes))

    def test_right_work_prints_the_fixed_lines_in_order(self):
        write(os.path.join(self.work, "decisions.md"), GOOD)
        lines, ok = self.finish()
        self.assertTrue(ok, lines)
        self.assertEqual(lines[0], f"Files: {self.skill}/references/go.md")
        self.assertEqual(lines[1], "Publish: decide.html with the db capability")
        self.assertTrue(lines[2].startswith("Q1: should a test file sit") and lines[2].endswith("Pick: in the package it tests"))
        self.assertEqual(lines[3:], ["Tasks: 4 use tasks in references/tests/go/", "check-reference.py: FAILS: 0",
                                     "decisions.py check: FAILS: 0", "Ready: yes"])
        self.assertTrue(os.path.isfile(os.path.join(self.work, "decide.html")))

    def test_nothing_to_decide_without_a_decisions_file(self):
        lines, ok = self.finish()
        self.assertTrue(ok)
        self.assertEqual(lines[1], "Publish: nothing to decide")
        self.assertNotIn("decisions.py check", " ".join(lines))

    def test_a_failed_check_is_listed_first_and_is_not_ready(self):
        with open(os.path.join(self.skill, "references", "go.md"), encoding="utf-8") as f:
            text = f.read()
        write(os.path.join(self.skill, "references", "go.md"), text.replace("**R2. Declare", "**R2. Currently declare"))
        lines, ok = self.finish()
        self.assertFalse(ok)
        self.assertTrue(lines[0].startswith("FAIL check-reference.py: time:"), lines)
        self.assertEqual((lines[-2], lines[-1]), ("check-reference.py: FAILS: 1", "Ready: no"))

    def test_changes_are_checked_when_there_are(self):
        notes = os.path.join(self.dir, "notes.md")
        write(notes, "- Name the loop variable tc.\n")
        write(os.path.join(self.work, "changes.md"), '- "Name the loop variable tc.": R3 names it\n')
        lines, ok = self.finish([notes])
        self.assertTrue(ok, lines)
        write(os.path.join(self.work, "changes.md"), "- R3 changed\n")
        lines, ok = self.finish([notes])
        self.assertFalse(ok)

    def test_the_script_exits_1_and_prints_usage_on_no_arguments(self):
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "finish.py")], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "finish.py"), self.skill, "go", self.work,
                            "--sources", *SOURCES, "--linters", *LINTERS], capture_output=True, text=True)
        self.assertEqual((p.returncode, p.stdout.strip().split("\n")[-1]), (0, "Ready: yes"))


if __name__ == "__main__":
    unittest.main()
