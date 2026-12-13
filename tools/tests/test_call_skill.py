# Copyright 2026 Bold Minds
"""call_skill.py: a skill's steps run in order from its skill.json; scripts decide, a fake Claude does the work."""

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest import mock

if TYPE_CHECKING:
    from types import ModuleType

HERE = Path(__file__).resolve().parents[1]

CHECK = """#!{python}
import sys
from pathlib import Path

if sys.argv[1] == "--inputs":
    if Path(sys.argv[2]).is_file():
        sys.exit(0)
    print("Missing: notes: a file with a number on each line")
    sys.exit(1)
result = Path(sys.argv[1]) / "result.md"
text = result.read_text() if result.is_file() else ""
fails = [] if text == "total: 3\\n" else ["FAIL C1: result.md isn't the total. Fix: add the numbers"]
for line in fails:
    print(line)
print(f"FAILS: {{len(fails)}}")
sys.exit(1 if fails else 0)
"""

FAKE_CLAUDE = """#!{python}
import json, sys
from pathlib import Path

here = Path(__file__).parent
argv = sys.argv[1:]
prompt = sys.stdin.read()
with (here / "calls.jsonl").open("a") as log:
    log.write(json.dumps({{"argv": argv, "prompt": prompt}}) + "\\n")
state_file = here / "state.json"
state = json.loads(state_file.read_text()) if state_file.is_file() else {{}}
if "--resume" in argv:
    session = argv[argv.index("--resume") + 1]
    mode, output = state[session]
else:
    session = f"s-{{len(state) + 1}}"
    mode = next((word for word in ("wrong", "stubborn", "crash", "budget", "ask") if f"MODE={{word}}" in prompt), "")
    output = next(line.split(": ", 1)[1] for line in prompt.splitlines() if line.startswith("- output: "))
    state[session] = [mode, output]
    state_file.write_text(json.dumps(state))
if mode == "crash":
    sys.stderr.write("boom\\n")
    sys.exit(3)
if mode == "budget":
    print(json.dumps({{"is_error": True, "subtype": "error_max_budget_usd", "session_id": session}}))
    sys.exit(0)
right = "--resume" in argv and mode != "stubborn"
Path(output).mkdir(parents=True, exist_ok=True)
(Path(output) / "result.md").write_text("total: 3\\n" if mode in ("", "ask") or right else "total: 9\\n")
reply = "done" + ("\\nQ1: Round to cents? Pick: yes" if mode == "ask" else "")
usage = {{argv[argv.index("--model") + 1]: {{}}}}
print(json.dumps({{"result": reply, "session_id": session, "total_cost_usd": 0.01, "modelUsage": usage}}))
"""


def load() -> ModuleType:
    """Import call_skill.py by its path.

    Returns:
        The module.

    Raises:
        ImportError: when the script can't be found.

    """
    spec = importlib.util.spec_from_file_location("call_skill", HERE / "call_skill.py")
    if spec is None or spec.loader is None:
        raise ImportError(HERE)
    module = importlib.util.module_from_spec(spec)
    sys.modules["call_skill"] = module
    spec.loader.exec_module(module)
    return module


call_skill = load()


def workflow(mode: str = "") -> dict[str, Any]:
    """Build the sum-notes skill's workflow; mode tells the fake Claude how to behave.

    Returns:
        skill.json's content, and its work file's text under "work".

    """
    flow: dict[str, Any] = {
        "inputs": [
            {"name": "notes", "must": "a file with a number on each line"},
            {"name": "output", "must": "a folder to write result.md in"},
        ],
        "steps": [
            {"type": "script", "cmd": "{skill}/scripts/check_result.py --inputs {notes}"},
            {"type": "claude", "cmd": "work.md", "model": "sonnet", "effort": "low", "budget_usd": 2},
            {
                "type": "script",
                "cmd": "{skill}/scripts/check_result.py {output}",
                "status": [{"type": "fail", "action": "claude", "cmd": "work.md", "retry": 2}],
            },
        ],
    }
    flow["work"] = f"Sum the numbers in {{notes}} and write {{output}}/result.md.{mode and f' MODE={mode}'}\n"
    return flow


class CallTest(unittest.TestCase):
    """The sum-notes skill, its notes and a fake Claude, built fresh for each test."""

    def setUp(self) -> None:
        """Build the skill, its notes and the fake Claude in a temporary folder."""
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.skill = self.root / "sum-notes"
        (self.skill / "scripts").mkdir(parents=True)
        check = self.skill / "scripts" / "check_result.py"
        check.write_text(CHECK.format(python=sys.executable), encoding="utf-8")
        check.chmod(0o755)
        self.notes = self.root / "notes.md"
        self.notes.write_text("1\n2\n", encoding="utf-8")
        self.out = self.root / "out"
        (self.root / "bin").mkdir()
        self.fake = self.root / "bin" / "claude"
        self.fake.write_text(FAKE_CLAUDE.format(python=sys.executable), encoding="utf-8")
        self.fake.chmod(0o755)
        self.write(workflow())

    def tearDown(self) -> None:
        """Remove the temporary folder."""
        self.tmp.cleanup()

    def write(self, flow: dict[str, Any]) -> None:
        """Write skill.json and work.md from a workflow."""
        flow = dict(flow)
        (self.skill / "work.md").write_text(flow.pop("work", "Sum.\n"), encoding="utf-8")
        (self.skill / "skill.json").write_text(json.dumps(flow), encoding="utf-8")

    def call(self, *given: str, claude: str | None = "fake") -> tuple[list[str], int]:
        """Run the skill with the fake Claude, from the temporary folder.

        Returns:
            The printed lines and the exit code.

        """
        pairs = list(given) or [f"notes={self.notes}", f"output={self.out}"]
        binary = str(self.fake) if claude == "fake" else claude
        return call_skill.call(self.skill, pairs, binary, self.root)

    def calls(self) -> list[dict[str, Any]]:
        """Read the fake Claude's log.

        Returns:
            Each call, oldest first.

        """
        log = self.fake.with_name("calls.jsonl")
        text = log.read_text(encoding="utf-8") if log.is_file() else ""
        return [json.loads(line) for line in text.splitlines()]

    def step(self, number: int, cmd: str, status: str) -> str:
        """Give the line a script step prints.

        Returns:
            The line.

        """
        target = {1: f"--inputs {self.notes}", 3: str(self.out)}[number]
        del cmd
        return f"step {number} script: {self.skill}/scripts/check_result.py {target}: {status}"


class TestHappyPath(CallTest):
    """The steps run in order, and the run succeeds."""

    def test_runs_every_step_in_order(self) -> None:
        """The input check, Claude, then the output check: each line printed, exit 0."""
        lines, code = self.call()
        self.assertEqual(
            lines,
            [
                self.step(1, "", "success"),
                "step 2 claude: work.md: done, session s-1; model sonnet, $0.010",
                self.step(3, "", "success"),
                "call-skill: success",
            ],
        )
        self.assertEqual(code, 0)
        self.assertEqual((self.out / "result.md").read_text(encoding="utf-8"), "total: 3\n")

    def test_claude_gets_the_work_file_on_its_model_effort_and_budget(self) -> None:
        """Claude runs headless with the step's settings and run.json's permissions, given the work and inputs."""
        self.call()
        [call] = self.calls()
        argv = call["argv"]
        self.assertEqual(argv[: argv.index("--allowedTools")][:2], ["-p", "--output-format"])
        settings = {flag: argv[argv.index(flag) + 1] for flag in ("--model", "--effort", "--max-budget-usd")}
        self.assertEqual(settings, {"--model": "sonnet", "--effort": "low", "--max-budget-usd": "2.00"})
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "acceptEdits")
        self.assertNotIn("--resume", argv)
        self.assertEqual(
            call["prompt"],
            f"Sum the numbers in {self.notes} and write {self.out}/result.md.\n\n"
            f"Inputs:\n- skill: {self.skill}\n- notes: {self.notes}\n- output: {self.out}\n",
        )

    def test_questions_print_before_the_last_line(self) -> None:
        """A Q line in Claude's reply is printed at the end, before the result."""
        self.write(workflow("ask"))
        lines, code = self.call()
        self.assertEqual(lines[-2:], ["Q1: Round to cents? Pick: yes", "call-skill: success"])
        self.assertEqual(code, 0)

    def test_a_success_action_runs(self) -> None:
        """A success entry's script runs after its step succeeds."""
        flow = workflow()
        flow["steps"][2]["status"].append({"type": "success", "action": "script", "cmd": "true"})
        self.write(flow)
        lines, _ = self.call()
        self.assertEqual(lines[-2:], ["  success: script true: success", "call-skill: success"])


class TestFixLoop(CallTest):
    """A failing check sends its lines back to Claude, then runs again."""

    def test_a_fix_in_the_same_session(self) -> None:
        """The check fails, Claude fixes in its session given the FAIL lines, and the check passes."""
        self.write(workflow("wrong"))
        lines, code = self.call()
        self.assertEqual(
            lines,
            [
                self.step(1, "", "success"),
                "step 2 claude: work.md: done, session s-1; model sonnet, $0.010",
                self.step(3, "", "fail"),
                "  FAIL C1: result.md isn't the total. Fix: add the numbers",
                "  FAILS: 1",
                "  fail: claude work.md: done, session s-1; model sonnet, $0.010",
                self.step(3, "", "success"),
                "call-skill: success",
            ],
        )
        self.assertEqual(code, 0)
        fix = self.calls()[1]
        self.assertEqual(fix["argv"][fix["argv"].index("--resume") + 1], "s-1")
        self.assertEqual(
            fix["prompt"],
            f"The check `{self.skill}/scripts/check_result.py {self.out}` failed. Fix what its lines name, then stop:"
            "\n\nFAIL C1: result.md isn't the total. Fix: add the numbers\nFAILS: 1",
        )

    def test_retries_run_out(self) -> None:
        """A fix that never passes stops the run after the retries: the check runs 1 + retry times."""
        self.write(workflow("stubborn"))
        lines, code = self.call()
        self.assertEqual(lines.count(self.step(3, "", "fail")), 3)
        self.assertEqual(len(self.calls()), 3)
        self.assertEqual((lines[-1], code), ("call-skill: fail at step 3", 1))

    def test_a_fail_with_no_entry_stops(self) -> None:
        """A failing script with no status entry stops the run with its lines."""
        flow = workflow("wrong")
        del flow["steps"][2]["status"]
        self.write(flow)
        lines, code = self.call()
        self.assertEqual(
            lines[-4:],
            [
                self.step(3, "", "fail"),
                "  FAIL C1: result.md isn't the total. Fix: add the numbers",
                "  FAILS: 1",
                "call-skill: fail at step 3",
            ],
        )
        self.assertEqual(code, 1)

    def test_a_fail_action_without_retry_runs_once_then_stops(self) -> None:
        """A fail entry with no retry runs its action once; the run then stops."""
        flow = workflow("wrong")
        flow["steps"][2]["status"] = [{"type": "fail", "action": "script", "cmd": "true"}]
        self.write(flow)
        lines, code = self.call()
        self.assertEqual(lines[-2:], ["  fail: script true: success", "call-skill: fail at step 3"])
        self.assertEqual(code, 1)

    def test_a_fix_for_a_work_file_not_yet_run_starts_fresh(self) -> None:
        """A Claude action on a work file no step ran gets the work file and the FAIL lines in a new session."""
        flow = workflow("wrong")
        flow["steps"][2]["status"][0]["cmd"] = "fix.md"
        self.write(flow)
        (self.skill / "fix.md").write_text("Fix {output}.\n", encoding="utf-8")
        self.call()
        fix = self.calls()[1]
        self.assertNotIn("--resume", fix["argv"])
        self.assertTrue(fix["prompt"].startswith(f"Fix {self.out}.\n\nInputs:\n"))
        self.assertIn("FAIL C1:", fix["prompt"])


class TestStops(CallTest):
    """Unhappy paths: each stops the run with a line saying why."""

    def test_a_short_input_stops_before_claude(self) -> None:
        """The input check fails: its Missing line prints, and Claude never runs."""
        lines, code = self.call(f"notes={self.root / 'none.md'}", f"output={self.out}")
        self.assertEqual(
            lines,
            [
                f"step 1 script: {self.skill}/scripts/check_result.py --inputs {self.root / 'none.md'}: fail",
                "  Missing: notes: a file with a number on each line",
                "call-skill: fail at step 1",
            ],
        )
        self.assertEqual((code, self.calls()), (1, []))

    def test_the_command_line_and_skill_json(self) -> None:
        """Each problem with the inputs given or with skill.json stops the run before any step."""
        bad_type = workflow()
        bad_type["steps"][0]["type"] = "check"
        unknown = workflow()
        unknown["steps"][0]["cmd"] = "{skill}/scripts/check_result.py --inputs {design}"
        cases = [
            ("an input not given", {}, [f"notes={self.notes}"], ["Missing: output: a folder to write result.md in"]),
            (
                "not a pair",
                {},
                ["notes"],
                [
                    "call-skill: 'notes' isn't <input>=<path>",
                    "Missing: notes: a file with a number on each line",
                    "Missing: output: a folder to write result.md in",
                ],
            ),
            ("an unknown input", {}, [f"notes={self.notes}", f"output={self.out}", "design=x"], None),
            (
                "a placeholder no input fills",
                unknown,
                None,
                ["call-skill: skill.json names {design}, which isn't an input"],
            ),
            ("a step type the schema doesn't have", bad_type, None, None),
        ]
        for name, flow, given, expected in cases:
            with self.subTest(name):
                self.write(flow or workflow())
                lines, code = self.call(*(given or []))
                self.assertEqual((lines[-1], code), ("call-skill: fail at step 0", 1), lines)
                if expected:
                    self.assertEqual(lines[:-1], expected)
        self.assertEqual(self.calls(), [])

    def test_a_skill_json_that_cannot_be_read(self) -> None:
        """No skill.json, or one that isn't JSON, says so."""
        (self.skill / "skill.json").write_text("{", encoding="utf-8")
        lines, _ = self.call()
        self.assertTrue(lines[0].startswith(f"call-skill: {self.skill}/skill.json: isn't JSON:"), lines)
        (self.skill / "skill.json").unlink()
        lines, _ = self.call()
        self.assertTrue(lines[0].startswith(f"call-skill: {self.skill}/skill.json: can't be read:"), lines)

    def test_claude_failures(self) -> None:
        """A crash, a budget stop, or no claude at all stops the run at the Claude step."""
        cases = [
            ("crash", "crash", "fake", "claude failed: boom"),
            ("budget", "budget", "fake", "claude failed: error_max_budget_usd"),
            ("no claude", "", None, "claude isn't on PATH"),
        ]
        for name, mode, claude, why in cases:
            with self.subTest(name):
                self.write(workflow(mode))
                lines, code = self.call(claude=claude)
                self.assertEqual(lines[-2:], [f"step 2 claude: work.md: {why}", "call-skill: fail at step 2"])
                self.assertEqual(code, 1)

    def test_a_script_that_cannot_start(self) -> None:
        """A step whose command doesn't exist fails with why."""
        flow = workflow()
        flow["steps"][0]["cmd"] = "{skill}/scripts/missing.py"
        self.write(flow)
        lines, _ = self.call()
        self.assertEqual(lines[0], f"step 1 script: {self.skill}/scripts/missing.py: fail")
        self.assertTrue(lines[1].startswith("  couldn't start: "), lines)


class TestMain(CallTest):
    """Run from the command line."""

    def test_main_prints_and_exits(self) -> None:
        """It prints the lines and exits 0 on success, 1 on a fail."""
        for given, code in (([f"notes={self.notes}", f"output={self.out}"], 0), ([], 1)):
            with self.subTest(code=code):
                stdout = io.StringIO()
                with (
                    mock.patch.object(call_skill.shutil, "which", return_value=str(self.fake)),
                    contextlib.chdir(self.root),
                    contextlib.redirect_stdout(stdout),
                ):
                    self.assertEqual(call_skill.main([str(self.skill), *given]), code)
                self.assertTrue(stdout.getvalue().endswith("success\n" if code == 0 else "fail at step 0\n"))


if __name__ == "__main__":
    unittest.main()
