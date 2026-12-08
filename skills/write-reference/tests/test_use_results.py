"""Unit test: use_results.py and transcript.py on fake use runs built from the Go fixture's tasks. No model.

Run: python3 -m unittest discover -s <this folder> -p 'test_*.py'
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
FIXTURE = os.path.join(HERE, "fixtures", "go", "write-go")
TASKS = os.path.join(FIXTURE, "references", "tests", "go")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


use_results = load("use_results", os.path.join(SCRIPTS, "use_results.py"))
transcript = load("transcript", os.path.join(SCRIPTS, "transcript.py"))


def session(path, read=None, cost=0.1):
    """A transcript.jsonl: one Read of `read` when given, and a result event costing `cost`."""
    events = [{"type": "assistant", "message": {"content": [{"type": "text", "text": "ok"}]}}]
    if read:
        events.append({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Read", "input": {"file_path": read}}]}})
    events.append({"type": "result", "total_cost_usd": cost, "result": "done"})
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(e) for e in events) + "\n")


def run(results, task, arm, k, overlay, opened, cost=0.1):
    """One try: files/ with `overlay` (good, bad or files) laid over, a transcript that did or didn't read the file."""
    d = os.path.join(results, task, arm, f"try-{k}")
    os.makedirs(d)
    shutil.copytree(os.path.join(TASKS, task, "files"), os.path.join(d, "work"))
    if overlay != "files":
        shutil.copytree(os.path.join(TASKS, task, overlay), os.path.join(d, "work"), dirs_exist_ok=True)
    session(os.path.join(d, "transcript.jsonl"), "/x/skills/write-go/references/go.md" if opened else None, cost)


class UseResults(unittest.TestCase):
    def setUp(self):
        self.results = tempfile.mkdtemp(prefix="use-")
        self.addCleanup(shutil.rmtree, self.results, True)

    def good_everywhere(self, skip=()):
        for t in ("1", "2", "3"):
            if t in skip:
                continue
            run(self.results, t, "with", 1, "good", True)
            run(self.results, t, "without", 1, "bad", False)
        run(self.results, "4", "with", 1, "good", False)
        run(self.results, "4", "without", 1, "good", False)

    def verdicts(self):
        return use_results.verdicts(self.results, FIXTURE, "go")

    def test_every_task_passes_when_with_follows_and_without_does_not(self):
        self.good_everywhere()
        lines, bad, cut, cost = self.verdicts()
        self.assertEqual((bad, cut), (0, []), lines)
        self.assertTrue(all(l.endswith("PASS") for l in lines), lines)
        self.assertAlmostEqual(cost, 0.8)

    def test_a_rule_both_arms_follow_is_cut(self):
        self.good_everywhere(skip=("2",))
        run(self.results, "2", "with", 1, "good", True)
        run(self.results, "2", "without", 1, "good", False)
        lines, bad, cut, _ = self.verdicts()
        self.assertEqual((bad, cut), (1, ["R2"]), lines)
        self.assertIn("CUT", lines[1])

    def test_a_rule_not_followed_with_the_reference_fails(self):
        self.good_everywhere(skip=("1",))
        run(self.results, "1", "with", 1, "bad", True)
        run(self.results, "1", "without", 1, "bad", False)
        lines, bad, cut, _ = self.verdicts()
        self.assertEqual((bad, cut), (1, []), lines)
        self.assertIn("isn't followed with the reference", lines[0])

    def test_a_rule_followed_without_opening_the_file_fails(self):
        self.good_everywhere(skip=("1",))
        run(self.results, "1", "with", 1, "good", False)
        run(self.results, "1", "without", 1, "bad", False)
        lines, bad, _, _ = self.verdicts()
        self.assertEqual(bad, 1, lines)
        self.assertIn("wasn't opened", lines[0])

    def test_a_control_that_opens_the_file_fails(self):
        self.good_everywhere(skip=())
        shutil.rmtree(os.path.join(self.results, "4", "with"))
        run(self.results, "4", "with", 1, "good", True)
        lines, bad, _, _ = self.verdicts()
        self.assertEqual(bad, 1, lines)
        self.assertIn("outside its area", lines[3])

    def test_a_control_with_wrong_output_fails(self):
        self.good_everywhere()
        shutil.rmtree(os.path.join(self.results, "4", "without"))
        run(self.results, "4", "without", 1, "files", False)
        lines, bad, _, _ = self.verdicts()
        self.assertEqual(bad, 1, lines)
        self.assertIn("output is wrong", lines[3])

    def test_a_missing_run_fails(self):
        self.good_everywhere(skip=("3",))
        lines, bad, _, _ = self.verdicts()
        self.assertEqual(bad, 1, lines)
        self.assertIn("a run is missing", lines[2])

    def test_two_tries_all_must_hold(self):
        for k in (1, 2):
            run(self.results, "1", "with", k, "good" if k == 1 else "bad", True)
            run(self.results, "1", "without", k, "bad", False)
        lines, bad, _, _ = use_results.verdicts(self.results, FIXTURE, "go")
        self.assertIn("with 1/2 follow", lines[0])
        self.assertIn("FAIL", lines[0])

    def test_the_script_prints_cut_cost_and_fails_last(self):
        self.good_everywhere(skip=("2",))
        run(self.results, "2", "with", 1, "good", True)
        run(self.results, "2", "without", 1, "good", False)
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "use_results.py"), self.results, FIXTURE, "go"],
                           capture_output=True, text=True)
        out = p.stdout.strip().split("\n")
        self.assertEqual(p.returncode, 1)
        self.assertEqual(out[-3:], ["Cut: R2", "Cost: $0.8000", "FAILS: 1"])


class Transcript(unittest.TestCase):
    def test_opened_cost_and_calls(self):
        d = tempfile.mkdtemp(prefix="tr-")
        self.addCleanup(shutil.rmtree, d, True)
        p = os.path.join(d, "t.jsonl")
        session(p, "/a/references/go.md", 0.25)
        self.assertTrue(transcript.opened(p, "references/go.md"))
        self.assertFalse(transcript.opened(p, "references/sql.md"))
        self.assertEqual(transcript.cost(p), 0.25)
        self.assertEqual(transcript.calls(p), [("Read", {"file_path": "/a/references/go.md"})])
        self.assertEqual(transcript.cost(os.path.join(d, "none.jsonl")), 0.0)


if __name__ == "__main__":
    unittest.main()
