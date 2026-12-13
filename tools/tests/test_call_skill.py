# Copyright 2026 Bold Minds
"""call_skill.py: a skill's steps run in order from its skill.json; scripts decide, a fake Claude does the work."""

import contextlib
import copy
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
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

QUIET_CHECK = """#!{python}
import sys
from pathlib import Path

result = Path(sys.argv[1]) / "result.md"
sys.exit(0 if result.is_file() and result.read_text() == "total: 3\\n" else 1)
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
modes = ("askwrong", "wrong", "stubborn", "crash", "budget", "exit1", "ask")
if "--resume" in argv:
    session = argv[argv.index("--resume") + 1]
    mode, output = state[session]
else:
    session = f"s-{{len(state) + 1}}"
    mode = next((word for word in modes if f"MODE={{word}}" in prompt), "")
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
good = mode in ("", "ask", "exit1") or right
(Path(output) / "result.md").write_text("total: 3\\n" if good else "total: 9\\n")
reply = "done" + ("\\nQ1: Round to cents? Pick: yes" if mode in ("ask", "askwrong") else "")
usage = {{argv[argv.index("--model") + 1]: {{}}}}
print(json.dumps({{"result": reply, "session_id": session, "total_cost_usd": 0.01, "modelUsage": usage}}))
sys.exit(1 if mode == "exit1" else 0)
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
    return {
        "inputs": [
            {"name": "notes", "must": "a file with a number on each line"},
            {"name": "output", "must": "a folder to write result.md in"},
        ],
        "steps": [
            {"type": "script", "cmd": "{skill}/scripts/check_result.py --inputs {notes}"},
            {"type": "claude", "cmd": "work.md", "model": "opus", "effort": "high", "budget_usd": 2},
            {
                "type": "script",
                "cmd": "{skill}/scripts/check_result.py {output}",
                "status": [{"type": "fail", "action": "claude", "cmd": "work.md", "retry": 2}],
            },
        ],
        "work": f"Sum the numbers in {{notes}} and write {{output}}/result.md.{mode and f' MODE={mode}'}\n",
    }


def changed(flow: dict[str, Any], path: list[Any], value: object) -> dict[str, Any]:
    """Copy a workflow with one value set, by its path.

    Returns:
        The changed copy.

    """
    flow = copy.deepcopy(flow)
    target: Any = flow
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return flow


def argv(model: str = "opus", budget: str = "2.00", *, effort: str = "high", resume: str = "") -> list[str]:
    """Give the arguments the fake Claude is called with, after the binary.

    Returns:
        The arguments.

    """
    settings = ["--model", model, *(["--effort", effort] if effort else []), *(["--resume", resume] if resume else [])]
    tools = call_skill.DEFAULTS["allowed_tools"]
    return [
        "-p",
        "--output-format",
        "json",
        *settings,
        "--max-budget-usd",
        budget,
        "--permission-mode",
        "acceptEdits",
        "--allowedTools",
        *tools,
    ]


WORK = "Sum the numbers in <notes> and write <out>/result.md."
INPUTS = "\n\nInputs:\n- skill: <skill>\n- notes: <notes>\n- output: <out>\n"
FIX = "The check `<skill>/scripts/check_result.py <out>` failed. Fix what its lines name, then stop:\n\n"
FAIL_TEXT = "FAIL C1: result.md isn't the total. Fix: add the numbers\nFAILS: 1"
DONE = "done, session s-1; model opus, $0.010"
FIRST = "step 1 script: <skill>/scripts/check_result.py --inputs <notes>: success"
CLAUDE = f"step 2 claude: work.md: {DONE}"
PASSED = "step 3 script: <skill>/scripts/check_result.py <out>: success"
FAILED = [
    "step 3 script: <skill>/scripts/check_result.py <out>: fail",
    *(f"  {line}" for line in FAIL_TEXT.split("\n")),
]
FIXED = f"  fail: claude work.md: {DONE}"


def first(mode: str = "") -> tuple[list[str], str]:
    """Give the call that runs step 2: its arguments and prompt.

    Returns:
        The call.

    """
    return argv(), WORK.removesuffix(".") + f".{mode and f' MODE={mode}'}" + INPUTS


def fix(text: str = FAIL_TEXT) -> tuple[list[str], str]:
    """Give a call that fixes in step 2's session after step 3 failed.

    Returns:
        The call.

    """
    return argv(resume="s-1"), FIX + text


@dataclass
class Case:
    """A row: how the skill is set up, what is given, and what comes out."""

    name: str
    lines: list[str]
    calls: list[tuple[list[str], str]]
    flow: dict[str, Any] = field(default_factory=workflow)
    files: dict[str, str] = field(default_factory=dict)
    given: list[str] = field(default_factory=lambda: ["notes=<notes>", "output=<out>"])
    claude: bool = True
    code: int = 0


class CallTest(unittest.TestCase):
    """The sum-notes skill, its notes and a fake Claude, built once, copied per row to a folder needing quotes."""

    @classmethod
    def setUpClass(cls) -> None:
        """Build the skill, its notes and the fake Claude once."""
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name) / "base"
        (cls.base / "sum-notes" / "scripts").mkdir(parents=True)
        for name, text in (("check_result.py", CHECK), ("check_quiet.py", QUIET_CHECK)):
            script = cls.base / "sum-notes" / "scripts" / name
            script.write_text(text.format(python=sys.executable), encoding="utf-8")
            script.chmod(0o755)
        (cls.base / "notes.md").write_text("1\n2\n", encoding="utf-8")
        (cls.base / "bin").mkdir()
        fake = cls.base / "bin" / "claude"
        fake.write_text(FAKE_CLAUDE.format(python=sys.executable), encoding="utf-8")
        fake.chmod(0o755)

    @classmethod
    def tearDownClass(cls) -> None:
        """Remove the temporary folder."""
        cls.tmp.cleanup()

    def arrange(self, case: Case, number: int) -> tuple[Path, dict[str, str]]:
        """Copy the base into the row's own folder and set up the row's skill.json and files.

        Returns:
            The row's root, and the path behind each <token> its lines and calls name.

        """
        root = Path(self.tmp.name) / f"{self._testMethodName}-{number}" / "a b'c"
        shutil.copytree(self.base, root)
        skill = root / "sum-notes"
        flow = dict(case.flow)
        (skill / "work.md").write_text(flow.pop("work", "Sum.\n"), encoding="utf-8")
        (skill / "skill.json").write_text(json.dumps(flow), encoding="utf-8")
        for name, text in case.files.items():
            (skill / name).write_text(text, encoding="utf-8")
        return root, {
            "<skill>": str(skill),
            "<notes>": str(root / "notes.md"),
            "<out>": str(root / "out"),
            "<root>": str(root),
        }

    @staticmethod
    def sub(text: str, paths: dict[str, str]) -> str:
        """Put the row's paths in a text's tokens.

        Returns:
            The text.

        """
        for token, path in paths.items():
            text = text.replace(token, path)
        return text

    def act_rows(self, cases: list[Case]) -> list[tuple[Path, dict[str, str], list[str], int]]:
        """Set up each row's own folder, then run call() on every row side by side.

        Returns:
            Each row's root, its paths, and the lines and exit code call() returned.

        """
        arranged = [self.arrange(case, number) for number, case in enumerate(cases)]

        def act(index: int) -> tuple[list[str], int]:
            root, paths = arranged[index]
            case = cases[index]
            given = [self.sub(pair, paths) for pair in case.given]
            claude = str(root / "bin" / "claude") if case.claude else None
            return call_skill.call(root / "sum-notes", given, claude, root)

        with ThreadPoolExecutor() as pool:
            results = list(pool.map(act, range(len(cases))))
        return [(root, paths, *result) for (root, paths), result in zip(arranged, results, strict=True)]

    def assert_rows(self, cases: list[Case], results: list[tuple[Path, dict[str, str], list[str], int]]) -> None:
        """Assert each row's lines, exit code and the calls Claude got, in a subTest per row."""
        for case, (root, paths, lines, code) in zip(cases, results, strict=True):
            with self.subTest(case.name):
                log = root / "bin" / "calls.jsonl"
                calls = (
                    [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.is_file() else []
                )
                expected = [(args, self.sub(prompt, paths)) for args, prompt in case.calls]
                self.assertEqual(
                    (lines, code, [(call["argv"], call["prompt"]) for call in calls]),
                    ([self.sub(line, paths) for line in case.lines], case.code, expected),
                )


class TestCall(CallTest):
    """call(): run a skill's steps in order."""

    def test_call_succeeds(self) -> None:
        """Every step passes, at once or after Claude fixes what a check names."""
        flow = workflow()
        quiet = changed(workflow("wrong"), ["steps", 2, "cmd"], "{skill}/scripts/check_quiet.py {output}")
        # Arrange
        cases = [
            Case("every step in order", [FIRST, CLAUDE, PASSED, "call-skill: success"], [first()]),
            Case(
                "a word in braces that is no input stays",
                [FIRST, CLAUDE, PASSED, "call-skill: success"],
                [(argv(), "Write JSON like {name: 3} to <out>/result.md." + INPUTS)],
                flow=flow | {"work": "Write JSON like {name: 3} to {output}/result.md.\n"},
            ),
            Case(
                "a name in double braces reaches Claude in single braces",
                [FIRST, CLAUDE, PASSED, "call-skill: success"],
                [(argv(), "Write <out>/result.md; the new skill names {output}." + INPUTS)],
                flow=flow | {"work": "Write {output}/result.md; the new skill names {{output}}.\n"},
            ),
            Case(
                "a fix in the same session on the step's settings",
                [FIRST, CLAUDE, *FAILED, FIXED, PASSED, "call-skill: success"],
                [first("wrong"), fix()],
                flow=workflow("wrong"),
            ),
            Case(
                "a check that fails silently still gets its fix",
                [
                    FIRST,
                    CLAUDE,
                    "step 3 script: <skill>/scripts/check_quiet.py <out>: fail",
                    FIXED,
                    "step 3 script: <skill>/scripts/check_quiet.py <out>: success",
                    "call-skill: success",
                ],
                [
                    first("wrong"),
                    (
                        argv(resume="s-1"),
                        FIX.replace("check_result", "check_quiet") + "(no output)",
                    ),
                ],
                flow=quiet,
            ),
            Case(
                "a fix by a work file not yet run starts a session of its own",
                [
                    FIRST,
                    CLAUDE,
                    *FAILED,
                    "  fail: claude fix.md: done, session s-2; model sonnet, $0.010",
                    PASSED,
                    "call-skill: success",
                ],
                [first("wrong"), (argv("sonnet", "5.00", effort=""), "Fix <out>." + INPUTS + "\n" + FIX + FAIL_TEXT)],
                flow=changed(workflow("wrong"), ["steps", 2, "status", 0, "cmd"], "fix.md"),
                files={"fix.md": "Fix {output}.\n"},
            ),
            Case(
                "a question from Claude prints once, at the end",
                [FIRST, CLAUDE, *FAILED, FIXED, PASSED, "Q1: Round to cents? Pick: yes", "call-skill: success"],
                [first("askwrong"), fix()],
                flow=workflow("askwrong"),
            ),
            Case(
                "a question a script prints prints at the end",
                [
                    FIRST,
                    CLAUDE,
                    PASSED,
                    "step 4 script: printf 'Q1: Keep the cents? Pick: yes\\n': success",
                    "Q1: Keep the cents? Pick: yes",
                    "call-skill: success",
                ],
                [first()],
                flow=flow
                | {"steps": [*flow["steps"], {"type": "script", "cmd": "printf 'Q1: Keep the cents? Pick: yes\\n'"}]},
            ),
            Case(
                "a success script runs",
                [FIRST, CLAUDE, PASSED, "  success: script true: success", "call-skill: success"],
                [first()],
                flow=changed(flow, ["steps", 2, "status"], [{"type": "success", "action": "script", "cmd": "true"}]),
            ),
            Case(
                "a success Claude action resumes its session with the work file",
                [FIRST, CLAUDE, PASSED, f"  success: claude work.md: {DONE}", "call-skill: success"],
                [first(), (argv(resume="s-1"), WORK)],
                flow=changed(flow, ["steps", 2, "status"], [{"type": "success", "action": "claude", "cmd": "work.md"}]),
            ),
        ]

        # Act
        results = self.act_rows(cases)

        # Assert
        self.assert_rows(cases, results)

    def test_call_fails(self) -> None:
        """The run stops with a line saying why: before any step, at a script, or at Claude."""
        flow = workflow()
        stop0 = "call-skill: fail at step 0"
        schema = "call-skill: <skill>/skill.json: "
        stubborn = workflow("stubborn")
        # Arrange
        cases = [
            Case(
                "retries run out",
                [FIRST, CLAUDE, *FAILED, FIXED, *FAILED, FIXED, *FAILED, "call-skill: fail at step 3"],
                [first("stubborn"), fix(), fix()],
                flow=stubborn,
                code=1,
            ),
            Case(
                "a fail with no status stops",
                [FIRST, CLAUDE, *FAILED, "call-skill: fail at step 3"],
                [first("wrong")],
                flow=changed(workflow("wrong"), ["steps", 2, "status"], []),
                code=1,
            ),
            Case(
                "a fail action without retry runs once, then the run stops",
                [FIRST, CLAUDE, *FAILED, "  fail: script true: success", "call-skill: fail at step 3"],
                [first("wrong")],
                flow=changed(
                    workflow("wrong"), ["steps", 2, "status"], [{"type": "fail", "action": "script", "cmd": "true"}]
                ),
                code=1,
            ),
            Case(
                "beside an action with retry, one without acts on the first fail only",
                [
                    FIRST,
                    CLAUDE,
                    *FAILED,
                    "  fail: script true: success",
                    FIXED,
                    *FAILED,
                    FIXED,
                    *FAILED,
                    "call-skill: fail at step 3",
                ],
                [first("stubborn"), fix(), fix()],
                flow=changed(
                    stubborn,
                    ["steps", 2, "status"],
                    [{"type": "fail", "action": "script", "cmd": "true"}, *stubborn["steps"][2]["status"]],
                ),
                code=1,
            ),
            Case(
                "a short input stops before Claude",
                [
                    "step 1 script: <skill>/scripts/check_result.py --inputs <root>/none.md: fail",
                    "  Missing: notes: a file with a number on each line",
                    "call-skill: fail at step 1",
                ],
                [],
                given=["notes=<root>/none.md", "output=<out>"],
                code=1,
            ),
            Case(
                "an input not given",
                ["Missing: output: a folder to write result.md in", stop0],
                [],
                given=["notes=<notes>"],
                code=1,
            ),
            Case(
                "a pair that isn't input=path",
                [
                    "call-skill: 'notes' isn't <input>=<path>",
                    "Missing: notes: a file with a number on each line",
                    "Missing: output: a folder to write result.md in",
                    stop0,
                ],
                [],
                given=["notes"],
                code=1,
            ),
            Case(
                "an input the skill doesn't have",
                ["call-skill: 'design' isn't an input of sum-notes: notes, output", stop0],
                [],
                given=["notes=<notes>", "output=<out>", "design=x"],
                code=1,
            ),
            Case(
                "a placeholder no input fills",
                ["call-skill: skill.json names {design}, which isn't an input", stop0],
                [],
                flow=changed(flow, ["steps", 0, "cmd"], "{skill}/scripts/check_result.py --inputs {design}"),
                code=1,
            ),
            Case(
                "a work file not there",
                ["call-skill: work file gone.md isn't in <skill>", stop0],
                [],
                flow=changed(flow, ["steps", 1, "cmd"], "gone.md"),
                code=1,
            ),
            Case(
                "a cmd that won't split",
                ["call-skill: cmd \"echo 'hi\" doesn't split into words: No closing quotation", stop0],
                [],
                flow=changed(flow, ["steps", 0, "cmd"], "echo 'hi"),
                code=1,
            ),
            Case(
                "an input named twice",
                ["call-skill: skill.json names input 'notes' twice", stop0],
                [],
                flow=flow | {"inputs": [*flow["inputs"], {"name": "notes", "must": "again"}]},
                code=1,
            ),
            Case(
                "a step kind the schema doesn't have",
                [
                    schema
                    + "steps/0/cmd: '{skill}/scripts/check_result.py --inputs {notes}' does not match '\\\\.md$'",
                    stop0,
                ],
                [],
                flow=changed(flow, ["steps", 0, "type"], "check"),
                code=1,
            ),
            Case(
                "an input named skill",
                [schema + "inputs/0/name: 'skill' should not be valid under {'const': 'skill'}", stop0],
                [],
                flow=changed(flow, ["inputs", 0, "name"], "skill"),
                code=1,
            ),
            Case(
                "a skill.json that isn't JSON",
                [schema + "isn't JSON: Expecting value, line 1", stop0],
                [],
                flow={"work": "Sum.\n"},
                files={"skill.json": "nope"},
                code=1,
            ),
            Case(
                "a claude that crashes",
                [FIRST, "step 2 claude: work.md: claude failed: boom", "call-skill: fail at step 2"],
                [first("crash")],
                flow=workflow("crash"),
                code=1,
            ),
            Case(
                "a claude that exits 1",
                [FIRST, "step 2 claude: work.md: claude failed: exit 1", "call-skill: fail at step 2"],
                [first("exit1")],
                flow=workflow("exit1"),
                code=1,
            ),
            Case(
                "a claude out of budget",
                [FIRST, "step 2 claude: work.md: claude failed: error_max_budget_usd", "call-skill: fail at step 2"],
                [first("budget")],
                flow=workflow("budget"),
                code=1,
            ),
            Case(
                "no claude",
                [FIRST, "step 2 claude: work.md: claude isn't on PATH", "call-skill: fail at step 2"],
                [],
                claude=False,
                code=1,
            ),
            Case(
                "a script that can't start",
                [
                    "step 1 script: <skill>/scripts/missing.py: fail",
                    '  couldn\'t start: [Errno 2] No such file or directory: "<skill>/scripts/missing.py"',
                    "call-skill: fail at step 1",
                ],
                [],
                flow=changed(flow, ["steps", 0, "cmd"], "{skill}/scripts/missing.py"),
                code=1,
            ),
        ]

        # Act
        results = self.act_rows(cases)

        # Assert
        self.assert_rows(cases, results)


class TestMain(CallTest):
    """main(): the command line."""

    @staticmethod
    def main(root: Path, *given: str) -> tuple[int, str]:
        """Run main from the row's folder with the fake Claude on PATH.

        Returns:
            The exit code and what it printed.

        """
        stdout = io.StringIO()
        with (
            mock.patch.object(call_skill.shutil, "which", return_value=str(root / "bin" / "claude")),
            contextlib.chdir(root),
            contextlib.redirect_stdout(stdout),
        ):
            code = call_skill.main([str(root / "sum-notes"), *given])
        return code, stdout.getvalue()

    def test_main_succeeds(self) -> None:
        """It prints every line and exits 0."""
        # Arrange
        root, paths = self.arrange(Case("main", [], []), 0)

        # Act
        code, printed = self.main(root, f"notes={paths['<notes>']}", f"output={paths['<out>']}")

        # Assert
        expected = [FIRST, CLAUDE, PASSED, "call-skill: success"]
        self.assertEqual((code, printed), (0, "".join(f"{self.sub(line, paths)}\n" for line in expected)))

    def test_main_fails(self) -> None:
        """With no inputs it prints what is missing and exits 1."""
        # Arrange
        root, _ = self.arrange(Case("main", [], []), 0)

        # Act
        code, printed = self.main(root)

        # Assert
        missing = "Missing: notes: a file with a number on each line\nMissing: output: a folder to write result.md in\n"
        self.assertEqual((code, printed), (1, missing + "call-skill: fail at step 0\n"))


if __name__ == "__main__":
    unittest.main()
