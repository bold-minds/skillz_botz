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
# the fixture's use tasks, each folder named for what it checks: R1, R2, R3 and the control
T1, T2, T3, CTL = ("wrapped-error-names-function", "sentinel-errors-in-errors-file", "table-test-cases-and-tc",
                   "control-python-slugify")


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
        for t in (T1, T2, T3):
            if t in skip:
                continue
            run(self.results, t, "with", 1, "good", True)
            run(self.results, t, "without", 1, "bad", False)
        run(self.results, CTL, "with", 1, "good", False)
        run(self.results, CTL, "without", 1, "good", False)

    def verdicts(self):
        return use_results.verdicts(self.results, FIXTURE, "go")

    def test_tasks_are_the_named_folders_in_rule_order_the_controls_last(self):
        self.assertEqual(use_results.ordered(TASKS), [T1, T2, T3, CTL])
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "use_results.py"), "--tasks", FIXTURE, "go"],
                           capture_output=True, text=True)
        self.assertEqual(p.stdout.split("\n")[:4], [f"{T1} R1", f"{T2} R2", f"{T3} R3", f"{CTL} none"])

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
        self.good_everywhere(skip=(T2,))
        self.three_tries(T2,["good", "good", "good"])
        lines, bad, cut, _ = self.verdicts()
        self.assertEqual((bad, cut), (1, ["R2"]), lines)
        self.assertIn("CUT", lines[1])
        self.assertIn("with 3/3 follow, without 3/3 follow", lines[1])

    def test_a_rule_both_arms_follow_in_one_try_is_not_cut_but_waits_for_three(self):
        self.good_everywhere(skip=(T2,))
        run(self.results, T2, "with", 1, "good", True)
        run(self.results, T2, "without", 1, "good", False)
        lines, bad, cut, _ = self.verdicts()
        self.assertEqual((bad, cut), (1, []), lines)
        self.assertIn("WAIT: both followed in 1 of 1 tries; run 3 before cutting", lines[1])

    def test_a_rule_both_arms_follow_in_two_tries_is_not_cut(self):
        self.good_everywhere(skip=(T2,))
        for k in (1, 2):
            run(self.results, T2, "with", k, "good", True)
            run(self.results, T2, "without", k, "good", False)
        lines, bad, cut, _ = self.verdicts()
        self.assertEqual((bad, cut), (1, []), lines)
        self.assertIn("both followed in 2 of 2 tries; run 3 before cutting", lines[1])

    def test_a_rule_followed_without_the_reference_in_only_some_of_three_tries_is_kept(self):
        self.good_everywhere(skip=(T2,))
        self.three_tries(T2,["good", "bad", "bad"])
        lines, bad, cut, _ = self.verdicts()
        self.assertEqual((bad, cut), (0, []), lines)
        self.assertIn("without 1/3 follow", lines[1])
        self.assertTrue(lines[1].endswith("PASS"), lines)

    def test_only_the_named_tasks_are_graded(self):
        self.good_everywhere()
        shutil.rmtree(os.path.join(self.results, T3))
        lines, bad, _, cost = use_results.verdicts(self.results, FIXTURE, "go", only=[T1, CTL])
        self.assertEqual((len(lines), bad), (2, 0), lines)
        self.assertTrue(lines[0].startswith(T1 + ": R1") and lines[1].startswith(CTL + ": none"), lines)
        self.assertAlmostEqual(cost, 0.1 * 4)

    def test_a_rule_not_followed_with_the_reference_fails(self):
        self.good_everywhere(skip=(T1,))
        run(self.results, T1, "with", 1, "bad", True)
        run(self.results, T1, "without", 1, "bad", False)
        lines, bad, cut, _ = self.verdicts()
        self.assertEqual((bad, cut), (1, []), lines)
        self.assertIn("isn't followed with the reference", lines[0])

    def test_the_script_running_is_not_checked_per_rule(self):
        # the with arm is given the rules in its prompt, so no Bash call is expected, and one is not graded
        self.good_everywhere(skip=(T1,))
        run(self.results, T1, "with", 1, "good", False)
        run(self.results, T1, "without", 1, "bad", True)
        lines, bad, _, _ = self.verdicts()
        self.assertEqual(bad, 0, lines)
        self.assertNotIn("script", lines[0])
        self.assertTrue(lines[0].endswith("PASS"), lines)

    def test_a_control_whose_session_ran_the_script_is_still_graded_on_its_output_only(self):
        self.good_everywhere()
        shutil.rmtree(os.path.join(self.results, CTL, "with"))
        run(self.results, CTL, "with", 1, "good", True)
        lines, bad, _, _ = self.verdicts()
        self.assertEqual(bad, 0, lines)

    def test_a_control_with_wrong_output_fails(self):
        self.good_everywhere()
        shutil.rmtree(os.path.join(self.results, CTL, "without"))
        run(self.results, CTL, "without", 1, "files", False)
        lines, bad, _, _ = self.verdicts()
        self.assertEqual(bad, 1, lines)
        self.assertIn("output is wrong", lines[3])

    def test_a_missing_run_fails(self):
        self.good_everywhere(skip=(T3,))
        lines, bad, _, _ = self.verdicts()
        self.assertEqual(bad, 1, lines)
        self.assertIn("a run is missing", lines[2])

    def test_two_tries_all_must_hold(self):
        for k in (1, 2):
            run(self.results, T1, "with", k, "good" if k == 1 else "bad", True)
            run(self.results, T1, "without", k, "bad", False)
        lines, bad, _, _ = use_results.verdicts(self.results, FIXTURE, "go")
        self.assertIn("with 1/2 follow", lines[0])
        self.assertIn("FAIL", lines[0])

    def test_the_script_prints_cut_cost_and_fails_last(self):
        self.good_everywhere(skip=(T2,))
        self.three_tries(T2,["good", "good", "good"])
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "use_results.py"), self.results, FIXTURE, "go"],
                           capture_output=True, text=True)
        out = p.stdout.strip().split("\n")
        self.assertEqual(p.returncode, 1)
        self.assertEqual(out[-3:], ["Cut: R2", "Cost: $1.2000", "FAILS: 1"])


def load_session(results, task, bash=None, cost=0.1):
    d = os.path.join(results, "load", task, "try-1")
    os.makedirs(d)
    session(os.path.join(d, "transcript.jsonl"), None, cost, bash)


RAN = "skills/write-go/scripts/guides.sh go"


class LoadingCheck(unittest.TestCase):
    """use_results.py --load: one session with the whole skill on a rule task, one on the control."""

    def setUp(self):
        self.results = tempfile.mkdtemp(prefix="load-")
        self.addCleanup(shutil.rmtree, self.results, True)

    def check(self):
        return use_results.loading(self.results, FIXTURE, "go")

    def test_passes_when_the_script_ran_with_the_area_for_the_rule_task_and_not_for_the_control(self):
        load_session(self.results, T1, RAN)
        load_session(self.results, CTL)
        lines, bad, cost = self.check()
        self.assertEqual(bad, 0, lines)
        self.assertEqual(len(lines), 2)
        self.assertTrue(all("PASS" in l for l in lines), lines)
        self.assertAlmostEqual(cost, 0.2)

    def test_fails_when_the_rule_task_never_ran_the_script(self):
        load_session(self.results, T1)
        load_session(self.results, CTL)
        lines, bad, _ = self.check()
        self.assertEqual(bad, 1, lines)
        self.assertIn("did not run with go", lines[0])

    def test_reading_the_reference_is_not_loading_it(self):
        load_session(self.results, T1, "cat skills/write-go/references/go.md")
        load_session(self.results, CTL)
        self.assertEqual(self.check()[1], 1)

    def test_the_script_run_for_another_area_does_not_count(self):
        load_session(self.results, T1, "skills/write-go/scripts/guides.sh sql")
        load_session(self.results, CTL)
        self.assertEqual(self.check()[1], 1)

    def test_fails_when_the_control_ran_the_script(self):
        load_session(self.results, T1, RAN)
        load_session(self.results, CTL, RAN)
        lines, bad, _ = self.check()
        self.assertEqual(bad, 1, lines)
        self.assertIn("outside the area", lines[1])

    def test_fails_when_the_control_session_is_missing(self):
        load_session(self.results, T1, RAN)
        lines, bad, _ = self.check()
        self.assertEqual(bad, 1, lines)
        self.assertIn("missing for the control task", lines[-1])

    def test_fails_when_the_rule_task_session_is_missing(self):
        load_session(self.results, CTL)
        lines, bad, _ = self.check()
        self.assertEqual(bad, 1, lines)
        self.assertIn("missing for a rule task", lines[-1])

    def test_the_script_prints_lines_cost_and_fails_last(self):
        load_session(self.results, T1)
        load_session(self.results, CTL)
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "use_results.py"), "--load", self.results, FIXTURE,
                            "go"], capture_output=True, text=True)
        out = p.stdout.strip().split("\n")
        self.assertEqual(p.returncode, 1)
        self.assertEqual(out[-2:], ["Cost: $0.2000", "FAILS: 1"])


FAKE_CLAUDE = r'''#!/usr/bin/env bash
# a stand-in for `claude -p <prompt> ...`: keeps the prompt, and runs the guides script when it was told to use the skill
printf '%s' "$2" > prompt.txt
echo "$PWD" >> "$FAKE_LOG"
if [[ "$2" == *"skills/write-go/SKILL.md"* && "$2" != *"slugify"* ]]; then
  echo '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"skills/write-go/scripts/guides.sh go"}}]}}'
fi
echo '{"type":"result","total_cost_usd":0.05,"result":"done"}'
'''
FAKE_JAIL = '''#!/usr/bin/env bash
# a stand-in for the jail: `JAIL --chdir <dir> <command...>` runs the command in the folder
cd "$2" && shift 2 && exec "$@"
'''


class UseSh(unittest.TestCase):
    """scripts/use.sh with a fake jail and a fake claude: what each session is given."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="use-sh-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        for name, body in (("claude", FAKE_CLAUDE), ("jail", FAKE_JAIL)):
            with open(os.path.join(self.bin, name), "w") as f:
                f.write(body)
            os.chmod(os.path.join(self.bin, name), 0o755)
        self.env = dict(os.environ, PATH=self.bin + os.pathsep + os.environ["PATH"],
                        JAIL=os.path.join(self.bin, "jail"), FAKE_LOG=os.path.join(self.tmp, "log.txt"))
        self.results = os.path.join(self.tmp, "results")

    def use(self, *args):
        return subprocess.run(["bash", os.path.join(SCRIPTS, "use.sh"), self.results, FIXTURE, "go", *args],
                              capture_output=True, text=True, env=self.env)

    def prompt(self, *parts):
        with open(os.path.join(self.results, *parts, "prompt.txt"), encoding="utf-8") as f:
            return f.read()

    def test_the_with_arm_gets_the_task_and_the_rules_the_guides_script_prints_never_the_skill(self):
        self.use("1", T1)
        rules = subprocess.run(["bash", "scripts/guides.sh", "go"], cwd=FIXTURE, capture_output=True, text=True).stdout
        with_prompt = self.prompt(T1, "with", "try-1")
        self.assertIn(rules.strip(), with_prompt)
        self.assertIn("LoadPort", with_prompt)
        self.assertNotIn("SKILL.md", with_prompt)
        self.assertFalse(os.path.exists(os.path.join(self.results, T1, "with", "try-1", "skills")))

    def test_the_without_arm_gets_the_task_alone_in_the_same_words(self):
        self.use("1", T1)
        rules = subprocess.run(["bash", "scripts/guides.sh", "go"], cwd=FIXTURE, capture_output=True, text=True).stdout
        without = self.prompt(T1, "without", "try-1")
        self.assertNotIn(rules.strip().split("\n")[0], without)
        self.assertNotIn("skill", without.lower())
        base = "Do this task in the folder `work/`. Nobody can answer questions during the run: choose and go on."
        self.assertTrue(self.prompt(T1, "with", "try-1").startswith(base))
        self.assertTrue(without.startswith(base))
        self.assertTrue(without.rstrip().endswith("or the text is not a number."), without)

    def test_each_task_runs_its_own_tries_per_arm(self):
        self.use("1", T1 + ":2", CTL + ":1")
        for t, arm, n in ((T1, "with", 2), (T1, "without", 2), (CTL, "with", 1), (CTL, "without", 1)):
            self.assertEqual(len(os.listdir(os.path.join(self.results, t, arm))), n, (t, arm))
        self.assertFalse(os.path.exists(os.path.join(self.results, T2)))

    def test_with_no_task_named_every_named_task_folder_runs_in_rule_order(self):
        p = self.use("1")
        with open(os.path.join(self.results, "tasks.txt"), encoding="utf-8") as f:
            self.assertEqual([l.split()[0] for l in f], [T1, T2, T3, CTL], p.stdout + p.stderr)
        for t in (T1, T2, T3, CTL):
            for arm in ("with", "without"):
                self.assertEqual(os.listdir(os.path.join(self.results, t, arm)), ["try-1"], (t, arm))
        self.assertIn(f"{T1}: R1: with", p.stdout)
        self.assertIn(f"{CTL}: none: with", p.stdout)

    def test_load_runs_two_sessions_with_the_whole_skill_the_rule_task_and_the_control(self):
        p = self.use_load()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(sorted(os.listdir(os.path.join(self.results, "load"))), sorted([T1, CTL]))
        for t in (T1, CTL):
            d = os.path.join(self.results, "load", t, "try-1")
            self.assertTrue(os.path.isfile(os.path.join(d, "skills", "write-go", "SKILL.md")))
            self.assertTrue(os.path.isfile(os.path.join(d, "skills", "write-go", "scripts", "guides.sh")))
            self.assertFalse(os.path.exists(os.path.join(d, "skills", "write-go", "references", "tests")))
        self.assertIn("step that loads the rules", self.prompt("load", T1, "try-1"))
        self.assertIn(f"load {T1}: R1: script ran 1/1 -> PASS", p.stdout)
        self.assertIn(f"load {CTL}: none: script ran 0/1 -> PASS", p.stdout)
        self.assertIn("Cost: $0.1000", p.stdout)
        self.assertTrue(p.stdout.rstrip().endswith("FAILS: 0"), p.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.results, T1, "with")))

    def use_load(self):
        return subprocess.run(["bash", os.path.join(SCRIPTS, "use.sh"), "--load", self.results, FIXTURE, "go"],
                              capture_output=True, text=True, env=self.env)

    def test_load_fails_when_the_skill_does_not_run_the_script(self):
        with open(os.path.join(self.bin, "claude"), "w") as f:
            f.write(FAKE_CLAUDE.replace("write-go/SKILL.md", "nothing/SKILL.md"))
        p = self.use_load()
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("FAIL: the guides script did not run with go", p.stdout)

    def test_at_most_six_sessions_at_a_time(self):
        with open(os.path.join(SCRIPTS, "use.sh"), encoding="utf-8") as f:
            self.assertIn("xargs -P 6", f.read())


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
