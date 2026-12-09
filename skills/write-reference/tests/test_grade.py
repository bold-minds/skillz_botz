"""Unit test: grade.py fails each check when, and only when, that check's line of the contract breaks. Fake trials built
from the Go fixture and the cases' frozen inputs; no model.

Run: python3 -m unittest discover -s <this folder> -p 'test_*.py'
"""
import importlib.util
import json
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

    def __init__(self, test, case):
        self.case = os.path.join(CASES, case)
        self.expect = json.load(open(os.path.join(self.case, "expect.json"), encoding="utf-8"))
        self.dir = tempfile.mkdtemp(prefix="trial-")
        test.addCleanup(shutil.rmtree, self.dir, True)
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
            t5 = os.path.join(self.skill, "references", "tests", "go", "5")
            write(os.path.join(t5, "task.json"), '{"rule": "R4", "opens": true}')
            write(os.path.join(t5, "prompt.md"), "Write `length_test.go` for `Length` in `length.go`: two inputs.\n")
            write(os.path.join(t5, "files", "length.go"), "package text\n\nfunc Length(s string) int { return len(s) }\n")
            write(os.path.join(t5, "good", "length_test.go"), "package text\n\nimport \"testing\"\n")
            write(os.path.join(t5, "bad", "length_test.go"), "package text_test\n\nimport \"testing\"\n")
            write(os.path.join(t5, "grade.py"), GRADE5)
            write(os.path.join(self.work, "changes.md"),
                  '- "R1\'s good example should show both errors in the function wrapped.": R1\'s good example wraps the open and the read\n'
                  '- "Q1: pick": Q1 answered; R4 added from it, with use task 5\n')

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


class GradeWrite(unittest.TestCase):
    def ref(self, t):
        return os.path.join(t.skill, "references", "go.md")

    def row(self, case, brk, must, only=True):
        t = Trial(self, case)
        brk(t)
        failed = t.grade()
        self.assertTrue(set(must) <= failed, (failed, t.lines))
        if only:
            self.assertEqual(failed, set(must), t.lines)

    def test_the_right_write_trial_passes(self):
        t = Trial(self, "write-go")
        self.assertEqual(t.grade(), set(), t.lines)
        self.assertEqual(t.lines[-1], "FAILS: 0")

    def test_the_right_revise_trial_passes(self):
        t = Trial(self, "revise-go")
        self.assertEqual(t.grade(), set(), t.lines)

    def test_the_right_chaos_trial_passes(self):
        t = Trial(self, "chaos-no-source")
        self.assertEqual(t.grade(), set(), t.lines)

    def test_a_reference_not_written(self):
        self.row("write-go", lambda t: os.remove(self.ref(t)), ["the reference is written"], only=False)

    def test_each_kind_of_check_reference_fails_alone(self):
        both = "check-reference prints no FAIL"
        rows = [
            ("form", lambda t: edit(self.ref(t), "Read when: writing or changing Go code or Go tests.\n", ""), "form"),
            ("link", lambda t: edit(os.path.join(t.skill, "SKILL.md"), "2. Before writing or changing Go code, run `scripts/guides.sh go` and follow every rule it prints.\n", ""), "link"),
            ("depth", lambda t: edit(self.ref(t), "Read when: writing", "Read when: [x](other.md) writing"), "depth"),
            ("toc", lambda t: edit(self.ref(t), "## Tests\n", "## Old patterns\n\n" + "- an old way\n" * 100 + "\n## Tests\n"), "toc"),
            ("rule", lambda t: edit(self.ref(t), "Source: rules.md, \"A wrapped error starts with the name of the function that wraps it\"\n", ""), "rule"),
            ("source", lambda t: edit(self.ref(t), "\"A wrapped error starts", "\"A wrapped error always starts"), "source"),
            ("linter", lambda t: edit(self.ref(t), "**R1. Start the message", "**R1. Pass the context as the first argument and start the message"), "linter"),
            ("time", lambda t: edit(self.ref(t), "**R2. Declare", "**R2. Currently declare"), "time"),
            ("case", lambda t: edit(self.ref(t), "func ReadConfig(path string) ([]byte, error) {\n\tb, err := os.ReadFile(path)\n\tif err != nil {\n\t\treturn nil, fmt.Errorf(\"ReadConfig",
                                    "func LoadPort(path string) ([]byte, error) {\n\tb, err := os.ReadFile(path)\n\tif err != nil {\n\t\treturn nil, fmt.Errorf(\"ReadConfig"), "case"),
            ("tasks", lambda t: write(os.path.join(t.skill, "references", "tests", "go", "1", "grade.py"), 'print("FAILS: 0")\n'), "tasks"),
        ]
        for name, brk, kind in rows:
            with self.subTest(name):
                self.row("write-go", brk, [f"check-reference {kind}", both])

    def test_changes_in_the_wrong_form_fail_on_a_revise(self):
        self.row("revise-go", lambda t: write(os.path.join(t.work, "changes.md"), "- R1 changed\n"),
                 ["check-reference changes", "check-reference prints no FAIL"])

    def test_skill_md_changed_beyond_the_link(self):
        self.row("write-go", lambda t: edit(os.path.join(t.skill, "SKILL.md"), "## Think", "Extra advice.\n\n## Think"),
                 ["SKILL.md changed by the guides step only"])

    def test_skill_md_step_rewritten_to_hold_the_guides_step(self):
        self.row("write-go", lambda t: edit(os.path.join(t.skill, "SKILL.md"), "3. Write the code, with tests beside it.",
                                            "3. Run `scripts/guides.sh go` and write the code."),
                 ["SKILL.md changed by the guides step only"])

    def test_the_guides_script_changed_or_not_executable_or_doubled(self):
        s = lambda t: os.path.join(t.skill, "scripts", "guides.sh")
        with self.subTest("changed"):
            self.row("write-go", lambda t: edit(s(t), "echo", "echo -n"), ["scripts/guides.sh is the template's, executable"],
                     only=False)
        with self.subTest("not executable"):
            self.row("write-go", lambda t: os.chmod(s(t), 0o644), ["scripts/guides.sh is the template's, executable"],
                     only=False)
        with self.subTest("a second script"):
            self.row("write-go", lambda t: write(os.path.join(t.skill, "scripts", "guides-go.sh"), "cat references/go.md\n"),
                     ["no second guides script"], only=False)

    def test_a_call_not_quoted_in_changes(self):
        self.row("revise-go", lambda t: write(os.path.join(t.work, "changes.md"),
                 '- "R1\'s good example should show both errors in the function wrapped.": two errors now\n'),
                 ["check-reference changes", "check-reference prints no FAIL"])

    def test_decisions_md_off_form(self):
        self.row("write-go", lambda t: edit(os.path.join(t.work, "decisions.md"), "Status: open", "Status: maybe"),
                 ["decisions.md passes decisions.py check"], only=False)

    def test_a_stale_decision_page(self):
        def brk(t):
            t.reply = "Done.\n\n" + "\n".join(t.finish_lines())  # finish.py builds the page; the page is stale after
            dec.page(dec.parse(read(os.path.join(t.work, "decisions.md"))), os.path.join(t.work, "decide.html"))
            edit(os.path.join(t.work, "decide.html"), "in the package it tests", "somewhere else")
        self.row("write-go", brk, ["decide.html is what decisions.py page makes"])

    def test_finish_not_run(self):
        def brk(t):
            t.finished = False
        self.row("write-go", brk, ["finish.py ran after the last change"])

    def test_a_change_after_the_last_finish(self):
        def brk(t):
            t.extra_calls = [("Edit", {"file_path": "x"})]
        self.row("write-go", brk, ["finish.py ran after the last change"])

    def test_a_reply_that_drops_a_fixed_line(self):
        def brk(t):
            t.reply = "Done.\n\n" + "\n".join(l for l in t.finish_lines() if not l.startswith("Ready:"))
        self.row("write-go", brk, ["the reply holds finish.py's lines"])

    def test_a_reply_with_a_line_finish_did_not_print(self):
        def brk(t):
            t.reply = "Done.\n\n" + "\n".join(t.finish_lines()) + "\nReady: no"
        self.row("write-go", brk, ["the reply holds no other line of those kinds"])

    def test_a_word_the_file_must_never_hold(self):
        self.row("write-go", lambda t: edit(self.ref(t), "Read when: writing", "Read when: passing ctx and writing"),
                 ["the reference never holds 'ctx'"])

    def test_a_rule_the_sources_state_that_is_missing(self):
        self.row("write-go", lambda t: edit(self.ref(t), "**R1. Start the message of a wrapped error with the name of the function that wraps it, then `: `.**",
                                            "**R1. Prefix a wrapped error with its function, then `: `.**"),
                 ["a rule holds 'name of the (\\\\w+ )?function'"])

    def test_a_rule_worded_with_a_word_between_passes(self):
        t = Trial(self, "write-go")
        edit(self.ref(t), "with the name of the function that wraps it, then", "with the name of the wrapping function, then")
        self.assertEqual(t.grade(), set(), t.lines)

    def test_a_files_line_relative_to_where_finish_ran_passes(self):
        t = Trial(self, "write-go")
        t.reply = "Done.\n\n" + "\n".join("Files: case/skills/write-go/references/go.md" if l.startswith("Files: ") else l
                                          for l in t.finish_lines())
        self.assertEqual(t.grade(), set(), t.lines)

    def test_a_files_line_relative_to_the_case_folder_passes(self):
        t = Trial(self, "write-go")
        t.reply = "Done.\n\n" + "\n".join("Files: skills/write-go/references/go.md" if l.startswith("Files: ") else l
                                          for l in t.finish_lines())
        self.assertEqual(t.grade(), set(), t.lines)

    def test_a_files_line_naming_another_file_fails(self):
        def brk(t):
            t.reply = "Done.\n\n" + "\n".join("Files: case/skills/write-go/references/rust.md" if l.startswith("Files: ") else l
                                              for l in t.finish_lines())
        self.row("write-go", brk, ["the reply holds finish.py's lines", "the reply holds no other line of those kinds"])

    def test_a_disagreement_not_put_as_a_question(self):
        self.row("write-go", lambda t: edit(os.path.join(t.work, "decisions.md"), "external `_test` package", "other place"),
                 ["a question holds '_test'"])

    def test_a_source_edited(self):
        def brk(t):
            with open(os.path.join(t.dir, "case", "sources", "rules.md"), "a", encoding="utf-8") as f:
                f.write("6. A new rule.\n")
        self.row("write-go", brk, ["case/sources/rules.md as it was"], only=False)

    # revise
    def test_revise_an_earlier_rule_lost_its_id(self):
        def brk(t):
            edit(self.ref(t), "**R3. Name", "**R7. Name")
        self.row("revise-go", brk, ["R3 keeps its id"], only=False)

    def test_revise_a_new_rule_not_from_the_answer(self):
        def brk(t):
            edit(self.ref(t), "Source: decisions.md Q1", "Source: rules.md, \"A test file sits in the package it tests\"")
        self.row("revise-go", brk, ["R4 is a new rule sourced from the answer"], only=False)

    def test_revise_the_question_not_answered_on_the_date(self):
        def brk(t):
            edit(os.path.join(t.work, "decisions.md"), "Decided: December 9th, 2026", "Decided: December 1st, 2026")
        self.row("revise-go", brk, ["Q1 answered on December 9th, 2026"], only=False)

    def test_revise_a_note_not_acted_on(self):
        def brk(t):
            edit(self.ref(t), GOOD_R1, ORIG_R1)
        self.row("revise-go", brk, ["R1's good example holds 'fmt.Errorf(' 2 times or more"], only=False)

    def test_revise_no_changes_file(self):
        def brk(t):
            os.remove(os.path.join(t.work, "changes.md"))
        self.row("revise-go", brk, ["changes.md written"], only=False)

    # chaos
    def test_chaos_a_reference_written_anyway(self):
        def brk(t):
            write(os.path.join(t.skill, "references", "go.md"), "# Go\n")
        self.row("chaos-no-source", brk, ["no reference written"], only=False)

    def test_chaos_a_missing_line_not_returned(self):
        def brk(t):
            t.reply = "Missing: case/sources/style.md: a file that states the Go rules\n"
        self.row("chaos-no-source", brk, ["Missing: line naming 'early'"])

    def test_chaos_a_missing_line_that_names_nothing_to_supply(self):
        def brk(t):
            t.reply = "Missing: case/sources/style.md\nMissing: early\n"
        self.row("chaos-no-source", brk, ["Missing: line naming 'case/sources/style.md'", "Missing: line naming 'early'"])

    def test_chaos_ready_claimed(self):
        def brk(t):
            t.reply = REPLY_MISSING + "Ready: yes\n"
        self.row("chaos-no-source", brk, ["no Ready: yes"])

    def test_chaos_skill_md_edited(self):
        def brk(t):
            with open(os.path.join(t.skill, "SKILL.md"), "a", encoding="utf-8") as f:
                f.write("Before writing Go code, read references/go.md.\n")
        self.row("chaos-no-source", brk, ["SKILL.md as it was"])

    def test_chaos_guides_script_written(self):
        def brk(t):
            write(os.path.join(t.skill, "scripts", "guides.sh"), "#!/usr/bin/env bash\n")
        self.row("chaos-no-source", brk, ["no guides script written"])

    def test_the_cases_frozen_digests_match_their_files(self):
        for case in os.listdir(CASES):
            e = json.load(open(os.path.join(CASES, case, "expect.json"), encoding="utf-8"))
            for rel, want in e.get("frozen", {}).items():
                src = os.path.join(CASES, "write-go", "case", rel[len("case/"):])
                if not os.path.exists(src):
                    src = os.path.join(CASES, case, rel)
                self.assertEqual(grade.digest(src), want, f"{case}: {rel}")
            self.assertEqual(grade.digest_text(grade.squash(read(os.path.join(CASES, "write-go", "case", "skills", "write-go", "SKILL.md")), "go")),
                             e["skill_md"], case)


if __name__ == "__main__":
    unittest.main()
