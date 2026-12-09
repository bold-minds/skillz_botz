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


def session(path, read=None, cost=0.1, bash=None):
    """A transcript.jsonl: one Read of `read` and one Bash of `bash` when given, and a result event costing `cost`."""
    events = [{"type": "assistant", "message": {"content": [{"type": "text", "text": "ok"}]}}]
    if read:
        events.append({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Read", "input": {"file_path": read}}]}})
    if bash:
        events.append({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Bash", "input": {"command": bash}}]}})
    events.append({"type": "result", "total_cost_usd": cost, "result": "done"})
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(e) for e in events) + "\n")


def run(results, task, arm, k, overlay, opened, cost=0.1, bash="skills/write-go/scripts/guides.sh go"):
    """One try: files/ with `overlay` (good, bad or files) laid over, a transcript that did or didn't run the script
    (`bash` is the command it ran when it did)."""
    d = os.path.join(results, task, arm, f"try-{k}")
    os.makedirs(d)
    shutil.copytree(os.path.join(TASKS, task, "files"), os.path.join(d, "work"))
    if overlay != "files":
        shutil.copytree(os.path.join(TASKS, task, overlay), os.path.join(d, "work"), dirs_exist_ok=True)
    session(os.path.join(d, "transcript.jsonl"), None, cost, bash if opened else None)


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

    def three_tries(self, task, without):
        """`task` done 3 times with the reference (right, opened) and 3 times without (`without`: overlays)."""
        for k in (1, 2, 3):
            run(self.results, task, "with", k, "good", True)
            run(self.results, task, "without", k, without[k - 1], False)

    def test_a_rule_both_arms_follow_in_every_one_of_three_tries_is_cut(self):
        self.good_everywhere(skip=("2",))
        self.three_tries("2", ["good", "good", "good"])
        lines, bad, cut, _ = self.verdicts()
        self.assertEqual((bad, cut), (1, ["R2"]), lines)
        self.assertIn("CUT", lines[1])
        self.assertIn("with 3/3 follow, without 3/3 follow", lines[1])

    def test_a_rule_both_arms_follow_in_one_try_is_not_cut_but_waits_for_three(self):
        self.good_everywhere(skip=("2",))
        run(self.results, "2", "with", 1, "good", True)
        run(self.results, "2", "without", 1, "good", False)
        lines, bad, cut, _ = self.verdicts()
        self.assertEqual((bad, cut), (1, []), lines)
        self.assertIn("WAIT: both followed in 1 of 1 tries; run 3 before cutting", lines[1])

    def test_a_rule_both_arms_follow_in_two_tries_is_not_cut(self):
        self.good_everywhere(skip=("2",))
        for k in (1, 2):
            run(self.results, "2", "with", k, "good", True)
            run(self.results, "2", "without", k, "good", False)
        lines, bad, cut, _ = self.verdicts()
        self.assertEqual((bad, cut), (1, []), lines)
        self.assertIn("both followed in 2 of 2 tries; run 3 before cutting", lines[1])

    def test_a_rule_followed_without_the_reference_in_only_some_of_three_tries_is_kept(self):
        self.good_everywhere(skip=("2",))
        self.three_tries("2", ["good", "bad", "bad"])
        lines, bad, cut, _ = self.verdicts()
        self.assertEqual((bad, cut), (0, []), lines)
        self.assertIn("without 1/3 follow", lines[1])
        self.assertTrue(lines[1].endswith("PASS"), lines)

    def test_only_the_named_tasks_are_graded(self):
        self.good_everywhere()
        shutil.rmtree(os.path.join(self.results, "3"))
        lines, bad, _, cost = use_results.verdicts(self.results, FIXTURE, "go", only=["1", "4"])
        self.assertEqual((len(lines), bad), (2, 0), lines)
        self.assertTrue(lines[0].startswith("1: R1") and lines[1].startswith("4: none"), lines)
        self.assertAlmostEqual(cost, 0.1 * 4)

    def test_a_rule_not_followed_with_the_reference_fails(self):
        self.good_everywhere(skip=("1",))
        run(self.results, "1", "with", 1, "bad", True)
        run(self.results, "1", "without", 1, "bad", False)
        lines, bad, cut, _ = self.verdicts()
        self.assertEqual((bad, cut), (1, []), lines)
        self.assertIn("isn't followed with the reference", lines[0])

    def test_a_rule_followed_without_running_the_script_fails(self):
        self.good_everywhere(skip=("1",))
        run(self.results, "1", "with", 1, "good", False)
        run(self.results, "1", "without", 1, "bad", False)
        lines, bad, _, _ = self.verdicts()
        self.assertEqual(bad, 1, lines)
        self.assertIn("script didn't run", lines[0])
        self.assertIn("script ran 0/1", lines[0])

    def test_reading_the_reference_without_the_script_is_not_the_script_running(self):
        self.good_everywhere(skip=("1",))
        run(self.results, "1", "with", 1, "good", True, bash="cat skills/write-go/references/go.md")
        run(self.results, "1", "without", 1, "bad", False)
        lines, bad, _, _ = self.verdicts()
        self.assertEqual(bad, 1, lines)
        self.assertIn("script didn't run", lines[0])

    def test_the_script_run_for_another_area_does_not_count(self):
        self.good_everywhere(skip=("1",))
        run(self.results, "1", "with", 1, "good", True, bash="skills/write-go/scripts/guides.sh sql")
        run(self.results, "1", "without", 1, "bad", False)
        lines, bad, _, _ = self.verdicts()
        self.assertEqual(bad, 1, lines)

    def test_a_control_that_runs_the_script_fails(self):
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
        self.three_tries("2", ["good", "good", "good"])
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "use_results.py"), self.results, FIXTURE, "go"],
                           capture_output=True, text=True)
        out = p.stdout.strip().split("\n")
        self.assertEqual(p.returncode, 1)
        self.assertEqual(out[-3:], ["Cut: R2", "Cost: $1.2000", "FAILS: 1"])


class Transcript(unittest.TestCase):
    def test_ran_means_a_bash_call_running_the_script_with_the_area(self):
        d = tempfile.mkdtemp(prefix="tr-")
        self.addCleanup(shutil.rmtree, d, True)
        p = os.path.join(d, "t.jsonl")
        for cmd, want in (("skills/x/scripts/guides.sh go", True), ("bash scripts/guides.sh svelte go", True),
                          ("cd s && scripts/guides.sh go | head", True), ("scripts/guides.sh", False),
                          ("scripts/guides.sh sql", False), ("scripts/guides.sh golang", False),
                          ("cat references/go.md", False), ("go test ./...", False)):
            session(p, None, 0.1, cmd)
            self.assertEqual(transcript.ran(p, "guides.sh", "go"), want, cmd)
        session(p, "/a/scripts/guides.sh go")  # a Read of a path is not a run
        self.assertFalse(transcript.ran(p, "guides.sh", "go"))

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
