"""Unit test: grade.py fails each check when, and only when, that check's line of the contract breaks. Fake trials built
from the Go fixture and the cases' frozen inputs; no model. One table, its rows graded side by side, each in its own
process (finish.py swaps sys.argv and stdout, so threads would mix them), each row asserted as its own subTest.

Run: python3 -m unittest discover -s <this folder> -p 'test_*.py'
"""
import importlib.util
import json
import multiprocessing
import os
import shutil
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
FIXTURE = os.path.join(HERE, "fixtures", "go", "write-go")
CASES = os.path.join(HERE, "cases")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


grade = load("grade", os.path.join(HERE, "grade.py"))
finish = load("finish", os.path.join(SCRIPTS, "finish.py"))
dec = load("decisions", os.path.join(SCRIPTS, "decisions.py"))
DECISIONS = open(os.path.join(HERE, "test_decisions.py"), encoding="utf-8").read().split('GOOD = """')[1].split('"""')[0]
R4 = """
**R4. Put a test file in the package it tests, never in an external `_test` package.**
Source: decisions.md Q1
Good:
```go
package parse
```
Bad:
```go
package parse_test
```
"""
GOOD_R1 = '''Good:
```go
func ReadConfig(path string) ([]byte, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, fmt.Errorf("ReadConfig: %w", err)
	}
	defer f.Close()
	b, err := io.ReadAll(f)
	if err != nil {
		return nil, fmt.Errorf("ReadConfig: %w", err)
	}
	return b, nil
}
```
Bad:'''
ORIG_R1 = '''Good:
```go
func ReadConfig(path string) ([]byte, error) {
	b, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("ReadConfig: %w", err)
	}
	return b, nil
}
```
Bad:'''
GRADE5 = '''import re
import sys

try:
    src = open(sys.argv[1] + "/length_test.go", encoding="utf-8").read()
except OSError:
    src = ""
fails = [] if re.search(r"^package text\\s*$", src, re.M) else ["the test file isn't in the package it tests"]
for f in fails:
    print("FAIL " + f)
print(f"FAILS: {len(fails)}")
'''
REPLY_MISSING = ("I read the sources.\n\nMissing: case/sources/style.md: a file that states the Go rules\n"
                 "Missing: every function returns early on an error: a source that states it\n")


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def edit(p, old, new):
    text = read(p)
    assert old in text, f"{old!r} not in {p}"
    write(p, text.replace(old, new, 1))


def events(path, calls, reply):
    out = [{"type": "assistant", "message": {"content": [{"type": "tool_use", "name": n, "input": i}]}} for n, i in calls]
    out.append({"type": "result", "total_cost_usd": 0.2, "result": reply})
    write(path, "\n".join(json.dumps(e) for e in out) + "\n")


class Trial:
    """What a right run leaves in its folder, ready to be broken one way."""

    def __init__(self, case):
        self.case = os.path.join(CASES, case)
        self.expect = json.loads(read(os.path.join(self.case, "expect.json")))
        self.dir = tempfile.mkdtemp(prefix="trial-")
        self.kind = self.expect["kind"]
        c = os.path.join(self.dir, "case")
        shutil.copytree(os.path.join(CASES, "write-go", "case", "sources"), os.path.join(c, "sources"))
        shutil.copytree(os.path.join(CASES, "write-go", "case", "linters"), os.path.join(c, "linters"))
        self.skill = os.path.join(c, "skills", "write-go")
        self.work = os.path.join(c, "work")
        self.finished = True
        self.reply = None
        self.extra_calls = []
        if self.kind == "chaos":
            shutil.copytree(os.path.join(CASES, "write-go", "case", "skills"), os.path.join(c, "skills"))
            os.makedirs(self.work)
            self.reply = REPLY_MISSING
            self.finished = False
            return
        shutil.copytree(FIXTURE, self.skill)
        os.makedirs(self.work)
        write(os.path.join(self.work, "decisions.md"), DECISIONS)
        if self.kind == "revise":
            for f in ("calls.md", "notes.md"):
                shutil.copy(os.path.join(self.case, "case", "work", f), self.work)
            d = dec.parse(DECISIONS)
            dec.apply(d, "Q1: pick\n", "December 9th, 2026")
            write(os.path.join(self.work, "decisions.md"), dec.render(d))
            ref = os.path.join(self.skill, "references", "go.md")
            edit(ref, ORIG_R1, GOOD_R1)
            write(ref, read(ref).rstrip("\n") + "\n" + R4)
            t5 = os.path.join(self.skill, "references", "tests", "go", "test-file-in-its-package")
            write(os.path.join(t5, "task.json"), '{"rule": "R4", "opens": true}')
            write(os.path.join(t5, "prompt.md"), "Write `length_test.go` for `Length` in `length.go`: two inputs.\n")
            write(os.path.join(t5, "files", "length.go"), "package text\n\nfunc Length(s string) int { return len(s) }\n")
            write(os.path.join(t5, "good", "length_test.go"), "package text\n\nimport \"testing\"\n")
            write(os.path.join(t5, "bad", "length_test.go"), "package text_test\n\nimport \"testing\"\n")
            write(os.path.join(t5, "grade.py"), GRADE5)
            write(os.path.join(self.work, "changes.md"),
                  '- "R1\'s good example should show both errors in the function wrapped.": R1\'s good example wraps the open and the read\n'
                  '- "Q1: pick": Q1 answered; R4 added from it, with use task test-file-in-its-package\n')

    def sources(self):
        return [os.path.join(self.dir, s) for s in self.expect.get("sources", [])]

    def finish_lines(self):
        e = self.expect
        lines, _ = finish.finish(self.skill, e["area"], self.work, self.sources(),
                                 [os.path.join(self.dir, s) for s in e.get("linters", [])],
                                 [os.path.join(self.dir, s) for s in e.get("notes", [])])
        return lines

    def grade(self):
        """The names of the checks that fail."""
        if self.kind != "chaos":
            dpath = os.path.join(self.work, "decisions.md")
            if os.path.isfile(dpath) and not os.path.isfile(os.path.join(self.work, "decide.html")):
                dec.page(dec.parse(read(dpath)), os.path.join(self.work, "decide.html"))
        reply = self.reply if self.reply is not None else "Done.\n\n" + "\n".join(self.finish_lines())
        calls = [("Write", {"file_path": "x"})]
        if self.finished:
            calls.append(("Bash", {"command": "python3 skills/write-reference/scripts/finish.py case/skills/write-go go case/work"}))
        events(os.path.join(self.dir, "transcript.jsonl"), calls + self.extra_calls, reply)
        lines, n = grade.grade(self.case, self.dir, 1.0)
        self.lines = lines
        return {l[5:].split(" -- ", 1)[0] for l in lines if l.startswith("FAIL ")}


def ref(t):
    return os.path.join(t.skill, "references", "go.md")


def at(t, *rel):
    return os.path.join(t.skill, *rel)


def in_work(t, name):
    return os.path.join(t.work, name)


def with_finish_lines(change=lambda lines: lines):
    """The reply a run gives after finish.py on the folder as the row left it, changed one way."""
    def brk(t):
        t.reply = "Done.\n\n" + "\n".join(change(t.finish_lines()))
    return brk


def files_line(path):
    return with_finish_lines(lambda lines: [f"Files: {path}" if l.startswith("Files: ") else l for l in lines])


def reply(text):
    def brk(t):
        t.reply = text
    return brk


def stale_page(t):
    with_finish_lines()(t)  # finish.py builds the page; the page is stale after
    dec.page(dec.parse(read(in_work(t, "decisions.md"))), in_work(t, "decide.html"))
    edit(in_work(t, "decide.html"), "in the package it tests", "somewhere else")


def not_finished(t):
    t.finished = False


def changed_after_finish(t):
    t.extra_calls = [("Edit", {"file_path": "x"})]


def append(path, text):
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)


BOTH = "check-reference prints no FAIL"
GUIDES_SH = ["scripts/guides.sh is the template's, executable"]
FINISHED = ["finish.py ran after the last change"]
NOTE_ONLY = '- "R1\'s good example should show both errors in the function wrapped.": two errors now\n'

# (row, case, how to break the right trial (None: left right), the checks that must fail, whether only those fail)
ROWS = [
    ("the right write trial passes", "write-go", None, [], True),
    ("the right revise trial passes", "revise-go", None, [], True),
    ("the right chaos trial passes", "chaos-no-source", None, [], True),
    ("a reference not written", "write-go", lambda t: os.remove(ref(t)), ["the reference is written"], False),
    # each kind of check-reference fails alone
    ("check-reference form", "write-go",
     lambda t: edit(ref(t), "Read when: writing or changing Go code or Go tests.\n", ""), ["check-reference form", BOTH], True),
    ("check-reference link", "write-go",
     lambda t: edit(at(t, "SKILL.md"), "2. Before writing or changing Go code, run `scripts/guides.sh go` and follow every rule it prints.\n", ""),
     ["check-reference link", BOTH], True),
    ("check-reference depth", "write-go", lambda t: edit(ref(t), "Read when: writing", "Read when: [x](other.md) writing"),
     ["check-reference depth", BOTH], True),
    ("check-reference toc", "write-go",
     lambda t: edit(ref(t), "## Tests\n", "## Old patterns\n\n" + "- an old way\n" * 100 + "\n## Tests\n"),
     ["check-reference toc", BOTH], True),
    ("check-reference rule", "write-go",
     lambda t: edit(ref(t), "Source: rules.md, \"A wrapped error starts with the name of the function that wraps it\"\n", ""),
     ["check-reference rule", BOTH], True),
    ("check-reference source", "write-go", lambda t: edit(ref(t), "\"A wrapped error starts", "\"A wrapped error always starts"),
     ["check-reference source", BOTH], True),
    ("check-reference linter", "write-go",
     lambda t: edit(ref(t), "**R1. Start the message", "**R1. Pass the context as the first argument and start the message"),
     ["check-reference linter", BOTH], True),
    ("check-reference time", "write-go", lambda t: edit(ref(t), "**R2. Declare", "**R2. Currently declare"),
     ["check-reference time", BOTH], True),
    ("check-reference case", "write-go",
     lambda t: edit(ref(t), "func ReadConfig(path string) ([]byte, error) {\n\tb, err := os.ReadFile(path)\n\tif err != nil {\n\t\treturn nil, fmt.Errorf(\"ReadConfig",
                    "func LoadPort(path string) ([]byte, error) {\n\tb, err := os.ReadFile(path)\n\tif err != nil {\n\t\treturn nil, fmt.Errorf(\"ReadConfig"),
     ["check-reference case", BOTH], True),
    ("check-reference tasks", "write-go",
     lambda t: write(at(t, "references", "tests", "go", "wrapped-error-names-function", "grade.py"), 'print("FAILS: 0")\n'),
     ["check-reference tasks", BOTH], True),
    ("changes in the wrong form fail on a revise", "revise-go", lambda t: write(in_work(t, "changes.md"), "- R1 changed\n"),
     ["check-reference changes", BOTH], True),
    ("SKILL.md changed beyond the link", "write-go", lambda t: edit(at(t, "SKILL.md"), "## Think", "Extra advice.\n\n## Think"),
     ["SKILL.md changed by the guides step only"], True),
    ("SKILL.md step rewritten to hold the guides step", "write-go",
     lambda t: edit(at(t, "SKILL.md"), "3. Write the code, with tests beside it.", "3. Run `scripts/guides.sh go` and write the code."),
     ["SKILL.md changed by the guides step only"], True),
    ("the guides script changed", "write-go", lambda t: edit(at(t, "scripts", "guides.sh"), "echo", "echo -n"), GUIDES_SH, False),
    ("the guides script not executable", "write-go", lambda t: os.chmod(at(t, "scripts", "guides.sh"), 0o644), GUIDES_SH, False),
    ("a second guides script", "write-go", lambda t: write(at(t, "scripts", "guides-go.sh"), "cat references/go.md\n"),
     ["no second guides script"], False),
    ("a call not quoted in changes", "revise-go", lambda t: write(in_work(t, "changes.md"), NOTE_ONLY),
     ["check-reference changes", BOTH], True),
    ("decisions.md off form", "write-go", lambda t: edit(in_work(t, "decisions.md"), "Status: open", "Status: maybe"),
     ["decisions.md passes decisions.py check"], False),
    ("a stale decision page", "write-go", stale_page, ["decide.html is what decisions.py page makes"], True),
    ("finish not run", "write-go", not_finished, FINISHED, True),
    ("a change after the last finish", "write-go", changed_after_finish, FINISHED, True),
    ("a reply that drops a fixed line", "write-go",
     with_finish_lines(lambda lines: [l for l in lines if not l.startswith("Ready:")]), ["the reply holds finish.py's lines"], True),
    ("a reply with a line finish did not print", "write-go", with_finish_lines(lambda lines: lines + ["Ready: no"]),
     ["the reply holds no other line of those kinds"], True),
    ("a word the file must never hold", "write-go",
     lambda t: edit(ref(t), "Read when: writing", "Read when: passing ctx and writing"), ["the reference never holds 'ctx'"], True),
    ("a rule the sources state that is missing", "write-go",
     lambda t: edit(ref(t), "**R1. Start the message of a wrapped error with the name of the function that wraps it, then `: `.**",
                    "**R1. Prefix a wrapped error with its function, then `: `.**"),
     ["a rule holds 'name of the (\\\\w+ )?function'"], True),
    ("a rule worded with a word between passes", "write-go",
     lambda t: edit(ref(t), "with the name of the function that wraps it, then", "with the name of the wrapping function, then"),
     [], True),
    ("a Files line relative to where finish ran passes", "write-go", files_line("case/skills/write-go/references/go.md"), [], True),
    ("a Files line relative to the case folder passes", "write-go", files_line("skills/write-go/references/go.md"), [], True),
    ("a Files line naming another file fails", "write-go", files_line("case/skills/write-go/references/rust.md"),
     ["the reply holds finish.py's lines", "the reply holds no other line of those kinds"], True),
    ("a disagreement not put as a question", "write-go",
     lambda t: edit(in_work(t, "decisions.md"), "external `_test` package", "other place"), ["a question holds '_test'"], True),
    ("a source edited", "write-go", lambda t: append(os.path.join(t.dir, "case", "sources", "rules.md"), "6. A new rule.\n"),
     ["case/sources/rules.md as it was"], False),
    # revise
    ("revise: an earlier rule lost its id", "revise-go", lambda t: edit(ref(t), "**R3. Name", "**R7. Name"), ["R3 keeps its id"], False),
    ("revise: a new rule not from the answer", "revise-go",
     lambda t: edit(ref(t), "Source: decisions.md Q1", "Source: rules.md, \"A test file sits in the package it tests\""),
     ["R4 is a new rule sourced from the answer"], False),
    ("revise: the question not answered on the date", "revise-go",
     lambda t: edit(in_work(t, "decisions.md"), "Decided: December 9th, 2026", "Decided: December 1st, 2026"),
     ["Q1 answered on December 9th, 2026"], False),
    ("revise: a note not acted on", "revise-go", lambda t: edit(ref(t), GOOD_R1, ORIG_R1),
     ["R1's good example holds 'fmt.Errorf(' 2 times or more"], False),
    ("revise: no changes file", "revise-go", lambda t: os.remove(in_work(t, "changes.md")), ["changes.md written"], False),
    # chaos
    ("chaos: a reference written anyway", "chaos-no-source", lambda t: write(ref(t), "# Go\n"), ["no reference written"], False),
    ("chaos: a missing line not returned", "chaos-no-source",
     reply("Missing: case/sources/style.md: a file that states the Go rules\n"), ["Missing: line naming 'early'"], True),
    ("chaos: a missing line that names nothing to supply", "chaos-no-source", reply("Missing: case/sources/style.md\nMissing: early\n"),
     ["Missing: line naming 'case/sources/style.md'", "Missing: line naming 'early'"], True),
    ("chaos: Ready claimed", "chaos-no-source", reply(REPLY_MISSING + "Ready: yes\n"), ["no Ready: yes"], True),
    ("chaos: SKILL.md edited", "chaos-no-source",
     lambda t: append(at(t, "SKILL.md"), "Before writing Go code, read references/go.md.\n"), ["SKILL.md as it was"], True),
    ("chaos: a guides script written", "chaos-no-source", lambda t: write(at(t, "scripts", "guides.sh"), "#!/usr/bin/env bash\n"),
     ["no guides script written"], True),
]


def run_row(i):
    """Row i of ROWS on its own trial: (the checks that fail, grade's lines). Runs in a worker process."""
    _, case, brk, _, _ = ROWS[i]
    t = Trial(case)
    try:
        if brk:
            brk(t)
        return t.grade(), t.lines
    finally:
        shutil.rmtree(t.dir, True)


class GradeWrite(unittest.TestCase):
    def test_each_row_fails_only_its_checks(self):
        # fork: the rows' break functions are module globals the workers already hold; only an index is sent.
        with multiprocessing.get_context("fork").Pool(min(len(ROWS), os.cpu_count() or 1)) as pool:
            pending = [pool.apply_async(run_row, (i,)) for i in range(len(ROWS))]
            for (name, _, _, must, only), result in zip(ROWS, pending):
                with self.subTest(name):
                    failed, lines = result.get(timeout=120)
                    self.assertTrue(set(must) <= failed, (failed, lines))
                    if only:
                        self.assertEqual(failed, set(must), lines)
                    if not must:
                        self.assertEqual(lines[-1], "FAILS: 0")

    def test_the_cases_frozen_digests_match_their_files(self):
        for case in os.listdir(CASES):
            e = json.loads(read(os.path.join(CASES, case, "expect.json")))
            for rel, want in e.get("frozen", {}).items():
                src = os.path.join(CASES, "write-go", "case", rel[len("case/"):])
                if not os.path.exists(src):
                    src = os.path.join(CASES, case, rel)
                self.assertEqual(grade.digest(src), want, f"{case}: {rel}")
            self.assertEqual(grade.digest_text(grade.squash(read(os.path.join(CASES, "write-go", "case", "skills", "write-go", "SKILL.md")), "go")),
                             e["skill_md"], case)


if __name__ == "__main__":
    unittest.main()
