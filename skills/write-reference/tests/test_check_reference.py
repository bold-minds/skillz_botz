"""Unit test: check-reference.py, one row per check, each proven to fail on a file that breaks only that check.
No model; the rows that run the use tasks' graders take a few seconds, the rest are instant.

Run: python3 -m unittest discover -s <this folder> -p 'test_*.py'
"""
import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
spec = importlib.util.spec_from_file_location("check_reference", os.path.join(SCRIPTS, "check-reference.py"))
check_reference = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_reference)

FIXTURE = os.path.join(HERE, "fixtures", "go", "write-go")
SOURCES_DIR = os.path.join(HERE, "cases", "write-go", "case", "sources")
RULES, GUIDE = os.path.join(SOURCES_DIR, "rules.md"), os.path.join(SOURCES_DIR, "guide.md")
LINTERS = os.path.join(HERE, "cases", "write-go", "case", "linters", ".golangci.yml")
REF = os.path.join("references", "go.md")
TASKS = os.path.join("references", "tests", "go")
# the fixture's use tasks, each folder named for what it checks: R1, R2, R3 and the control
T1, T2, T3, CTL = ("wrapped-error-names-function", "sentinel-errors-in-errors-file", "table-test-cases-and-tc",
                   "control-python-slugify")


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


class Row:
    """A skill folder copied from the fixture, changed one way, and checked."""

    def __init__(self, test):
        self.dir = tempfile.mkdtemp(prefix="skill-")
        test.addCleanup(shutil.rmtree, self.dir, True)
        self.skill = os.path.join(self.dir, "write-go")
        shutil.copytree(FIXTURE, self.skill)

    def edit(self, rel, old, new):
        text = read(os.path.join(self.skill, rel))
        assert old in text, f"{old!r} not in {rel}"
        write(os.path.join(self.skill, rel), text.replace(old, new, 1))

    def put(self, rel, text):
        write(os.path.join(self.skill, rel), text)

    def drop(self, rel):
        p = os.path.join(self.skill, rel)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)

    def check(self, tasks=False, **over):
        args = {"sources": [RULES, GUIDE], "linters": [LINTERS], "notes": [], "decisions": None, "changes": None}
        args.update(over)
        keep = check_reference.check_tasks
        if not tasks:
            check_reference.check_tasks = lambda *a: []
        try:
            return check_reference.check(self.skill, "go", args)
        finally:
            check_reference.check_tasks = keep


def kinds(fails):
    return sorted({f.split(":", 1)[0] for f in fails})


class CheckReference(unittest.TestCase):
    def fails(self, row, kind, said=None, **kw):
        got = row.check(**kw)
        self.assertEqual(kinds(got), [kind], got)
        if said:
            self.assertTrue(any(said in f for f in got), got)

    def test_the_right_reference_passes_every_check_including_the_tasks(self):
        self.assertEqual(Row(self).check(tasks=True), [])

    # form
    def test_form_no_title(self):
        r = Row(self)
        r.edit(REF, "# Go\n", "")
        self.fails(r, "form", "no `# <title>`")

    def test_form_no_read_when(self):
        r = Row(self)
        r.edit(REF, "Read when: writing or changing Go code or Go tests.\n", "")
        self.fails(r, "form", "Read when")

    def test_form_text_between_rules(self):
        r = Row(self)
        r.edit(REF, "## Tests\n", "## Tests\n\nTests are important.\n")
        self.fails(r, "form", "text outside a rule")

    def test_form_a_section_without_rules(self):
        r = Row(self)
        r.edit(REF, "## Tests\n", "## Empty\n\n## Tests\n")
        self.fails(r, "form", "has no rules")

    def test_form_a_rule_not_on_one_line(self):
        r = Row(self)
        r.edit(REF, "**R3. Name a table test's slice `cases` and its loop variable `tc`, and run each case with "
                    "`t.Run(tc.name, ...)`.**", "**R3. Name a table test's slice\nand its loop variable.**")
        got = r.check()
        self.assertIn("form", kinds(got), got)

    def test_form_an_id_used_twice(self):
        r = Row(self)
        r.edit(REF, "**R3. Name", "**R2. Name")
        self.fails(r, "form", "used twice")

    def test_form_text_before_the_first_section(self):
        r = Row(self)
        r.edit(REF, "## Errors", "Go is a language.\n\n## Errors")
        self.fails(r, "form", "before the first section")

    def test_form_no_file(self):
        r = Row(self)
        r.drop(REF)
        self.fails(r, "form", "no references/go.md")

    # link
    STEP = "2. Before writing or changing Go code, run `scripts/guides.sh go` and follow every rule it prints.\n"
    RUN = "Before writing Go code, run `scripts/guides.sh go` and follow every rule it prints.\n"

    def test_link_no_step_runs_the_script(self):
        r = Row(self)
        r.edit("SKILL.md", self.STEP, "")
        self.fails(r, "link", "no step that runs scripts/guides.sh")

    def test_link_a_read_line_alone_is_not_a_link(self):
        r = Row(self)
        r.edit("SKILL.md", self.STEP, "2. Before writing or changing Go code, read references/go.md.\n")
        self.fails(r, "link", "no step that runs scripts/guides.sh")

    def test_link_a_step_that_runs_the_script_without_the_area(self):
        r = Row(self)
        r.edit("SKILL.md", "Before writing or changing Go code, run `scripts/guides.sh go`",
               "Before writing code, run `scripts/guides.sh`")
        self.fails(r, "link", "no step that runs scripts/guides.sh")

    def test_link_without_when(self):
        r = Row(self)
        r.edit("SKILL.md", "Before writing or changing Go code, run `scripts/guides.sh go` and follow every rule it prints.",
               "Run `scripts/guides.sh go`.")
        self.fails(r, "link", "when to run")

    def test_link_only_in_the_inputs(self):
        r = Row(self)
        r.edit("SKILL.md", self.STEP, "")
        r.edit("SKILL.md", "- What the code must do, and the package it goes in.\n",
               "- What the code must do, and the package it goes in.\n- " + self.RUN)
        self.fails(r, "link", "not a step")

    def test_link_only_before_the_first_section(self):
        r = Row(self)
        r.edit("SKILL.md", self.STEP, "")
        r.edit("SKILL.md", "# Write go\n", "# Write go\n\n" + self.RUN)
        self.fails(r, "link", "before the first section")

    def test_link_a_read_line_beside_the_step(self):
        r = Row(self)
        r.edit("SKILL.md", self.STEP, self.STEP + "3. Before writing Go code, read references/go.md.\n")
        self.fails(r, "link", "still has a read line")

    def test_link_no_script(self):
        r = Row(self)
        r.drop("scripts/guides.sh")
        self.fails(r, "link", "has no scripts/guides.sh")

    def test_link_a_script_that_is_not_executable(self):
        r = Row(self)
        os.chmod(os.path.join(r.skill, "scripts", "guides.sh"), 0o644)
        self.fails(r, "link", "not executable")

    def test_link_a_script_that_prints_nothing_for_the_area(self):
        r = Row(self)
        r.put("scripts/guides.sh", "#!/usr/bin/env bash\necho nothing\n")
        os.chmod(os.path.join(r.skill, "scripts", "guides.sh"), 0o755)
        self.fails(r, "link", "doesn't print references/go.md")

    def test_link_a_script_that_prints_another_area(self):
        r = Row(self)
        r.put("references/sql.md", "# Sql\n")
        r.put("scripts/guides.sh", "#!/usr/bin/env bash\ncat \"$(dirname \"$0\")/../references/sql.md\"\n")
        os.chmod(os.path.join(r.skill, "scripts", "guides.sh"), 0o755)
        self.fails(r, "link", "doesn't print references/go.md")

    def test_link_a_second_guides_script(self):
        r = Row(self)
        r.put("scripts/guides-go.sh", "#!/usr/bin/env bash\ncat \"$(dirname \"$0\")/../references/go.md\"\n")
        os.chmod(os.path.join(r.skill, "scripts", "guides-go.sh"), 0o755)
        self.fails(r, "link", "a second guides script")

    def test_link_in_a_step_passes(self):
        r = Row(self)
        self.assertEqual([f for f in r.check() if f.startswith("link")], [])

    def test_link_in_the_inputs_and_in_a_step_passes(self):
        r = Row(self)
        r.edit("SKILL.md", "- What the code must do, and the package it goes in.\n",
               "- What the code must do, and the package it goes in.\n- The Go rules, from `scripts/guides.sh go`.\n")
        self.assertEqual([f for f in r.check() if f.startswith("link")], [])

    def test_link_one_step_for_two_areas_passes(self):
        r = Row(self)
        r.put("references/svelte.md", "# Svelte\n")
        r.edit("SKILL.md", self.STEP, "2. Before the work, run `scripts/guides.sh <areas the task touches>` and follow every "
                                      "rule it prints. Areas: go (Go code), svelte (components).\n")
        self.assertEqual([f for f in r.check() if f.startswith("link")], [])
        out = subprocess.run([os.path.join(r.skill, "scripts", "guides.sh"), "go", "svelte"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0)
        self.assertTrue(out.stdout.index("# Go") < out.stdout.index("# Svelte"))

    def test_the_script_names_the_areas_when_one_is_missing_or_none_is_given(self):
        r = Row(self)
        sh = os.path.join(r.skill, "scripts", "guides.sh")
        miss = subprocess.run([sh, "go", "rust"], capture_output=True, text=True)
        self.assertEqual((miss.returncode, miss.stdout), (1, ""))
        self.assertIn("areas: go", miss.stderr)
        none = subprocess.run([sh], capture_output=True, text=True)
        self.assertEqual(none.returncode, 2)
        bad = subprocess.run([sh, "../SKILL"], capture_output=True, text=True)
        self.assertEqual((bad.returncode, bad.stdout), (1, ""))

    # depth
    def test_depth_a_link_to_another_markdown_file(self):
        r = Row(self)
        r.edit(REF, "Read when: writing", "Read when: [more](other.md) writing")
        self.fails(r, "depth", "other.md")

    def test_depth_another_reference_named(self):
        r = Row(self)
        r.edit(REF, "Read when: writing", "Read when: see references/sql.md or writing")
        self.fails(r, "depth", "references/sql.md")

    def test_depth_a_link_to_a_page_passes(self):
        r = Row(self)
        r.edit(REF, "Read when: writing", "Read when: [docs](https://go.dev/doc/effective_go.md) or writing")
        self.assertEqual(r.check(), [])

    # toc
    def long(self, r):
        r.edit(REF, "## Tests\n", "## Old patterns\n\n" + "- an old way\n" * 100 + "\n## Tests\n")

    def test_toc_missing_when_long(self):
        r = Row(self)
        self.long(r)
        self.fails(r, "toc", "no `## Contents`")

    def test_toc_not_matching_the_headings(self):
        r = Row(self)
        self.long(r)
        r.edit(REF, "## Errors", "## Contents\n\n- Errors\n- Tests\n\n## Errors")
        self.fails(r, "toc", "Contents lists")

    def test_toc_matching_passes(self):
        r = Row(self)
        self.long(r)
        r.edit(REF, "## Errors", "## Contents\n\n- [Errors](#errors)\n- [Old patterns](#old-patterns)\n- [Tests](#tests)\n\n## Errors")
        self.assertEqual(r.check(), [])

    # rule
    def test_rule_no_good_example(self):
        r = Row(self)
        text = read(os.path.join(r.skill, REF))
        start = text.index("Good:\n```go\nfunc ReadConfig")
        end = text.index("Bad:", start)
        r.put(REF, text[:start] + text[end:])
        self.fails(r, "rule", "R1 has no good example")

    def test_rule_no_bad_example(self):
        r = Row(self)
        text = read(os.path.join(r.skill, REF))
        start = text.index("Bad:\n```go\nfunc ReadConfig")
        end = text.index("**R2.", start)
        r.put(REF, text[:start] + "\n" + text[end:])
        self.fails(r, "rule", "R1 has no bad example")

    def test_rule_an_empty_example(self):
        r = Row(self)
        r.edit(REF, "Bad:\n```go\n// parse.go\nvar ErrEmpty = errors.New(\"empty\")\n```", "Bad:\n```go\n```")
        self.fails(r, "rule", "empty")

    def test_rule_good_and_bad_the_same(self):
        r = Row(self)
        r.edit(REF, "// parse.go\nvar ErrEmpty = errors.New(\"empty\")", "// errors.go\nvar (\n\tErrEmpty   = errors.New(\"empty\")\n"
                    "\tErrTooLong = errors.New(\"too long\")\n)")
        self.fails(r, "rule", "the same")

    def test_rule_no_source(self):
        r = Row(self)
        r.edit(REF, "Source: rules.md, \"A wrapped error starts with the name of the function that wraps it\"\n", "")
        self.fails(r, "rule", "no `Source:` line")

    # source
    def test_source_none_of_those_given(self):
        r = Row(self)
        r.edit(REF, "Source: rules.md, \"A wrapped error", "Source: my habits, \"A wrapped error")
        self.fails(r, "source", "names none of the sources given")

    def test_source_no_source_given_at_all(self):
        got = Row(self).check(sources=[])
        self.assertEqual(kinds(got), ["source"], got)
        self.assertEqual(len(got), 3)

    def test_source_a_quote_the_source_does_not_hold(self):
        r = Row(self)
        r.edit(REF, "\"A wrapped error starts with the name", "\"A wrapped error always starts with the name")
        self.fails(r, "source", "is not in rules.md")

    def test_source_a_file_with_no_quote(self):
        r = Row(self)
        r.edit(REF, "Source: rules.md, \"A wrapped error starts with the name of the function that wraps it\"", "Source: rules.md")
        self.fails(r, "source", "gives no quote")

    def test_source_an_unread_url_needs_no_quote(self):
        r = Row(self)
        r.edit(REF, "Source: rules.md, \"A wrapped error starts with the name of the function that wraps it\"",
               "Source: https://go.dev/doc/effective_go")
        self.assertEqual(r.check(sources=[RULES, "https://go.dev/doc/effective_go"]), [])

    def test_source_a_question_not_yet_answered(self):
        r = Row(self)
        r.edit(REF, "Source: rules.md, \"A wrapped error starts with the name of the function that wraps it\"", "Source: decisions.md Q1")
        d = os.path.join(r.dir, "decisions.md")
        write(d, "# Decisions: go\n\n## Proposals\n\n## Questions\n\n### Q1\nQuestion: q\nBlocks: b\nPick: p\nWhy: w\nStatus: open\n")
        self.fails(r, "source", "has not answered", decisions=d)

    def test_source_an_answered_question_passes(self):
        r = Row(self)
        r.edit(REF, "Source: rules.md, \"A wrapped error starts with the name of the function that wraps it\"", "Source: decisions.md Q1")
        d = os.path.join(r.dir, "decisions.md")
        write(d, "# Decisions: go\n\n## Proposals\n\n## Questions\n\n### Q1\nQuestion: q\nBlocks: b\nPick: p\nWhy: w\n"
                 "Status: answered: p\nDecided: December 9th, 2026\n")
        self.assertEqual(r.check(decisions=d), [])

    # linter
    def test_linter_a_rule_a_config_already_checks(self):
        r = Row(self)
        r.edit(REF, "**R1. Start the message", "**R1. Pass the context as the first argument and start the message")
        self.fails(r, "linter", "context-as-argument")

    def test_linter_without_configs_nothing_to_repeat(self):
        r = Row(self)
        r.edit(REF, "**R1. Start the message", "**R1. Pass the context as the first argument and start the message")
        self.assertEqual(r.check(linters=[]), [])

    # time
    def test_time_a_dating_word(self):
        r = Row(self)
        r.edit(REF, "**R2. Declare", "**R2. Currently declare")
        self.fails(r, "time", "Currently")

    def test_time_a_year(self):
        r = Row(self)
        r.edit(REF, "Read when: writing", "Read when: since 2024 writing")
        self.fails(r, "time", "2024")

    def test_time_old_patterns_and_sources_are_exempt(self):
        r = Row(self)
        r.edit(REF, "## Tests\n", "## Old patterns\n\n- Until 2023 we named it tests.\n\n## Tests\n")
        r.edit(REF, "Source: rules.md, \"A table test", "Source: rules.md (December 2026), \"A table test")
        self.assertEqual(r.check(), [])

    # case
    def test_case_a_name_a_use_task_defines(self):
        r = Row(self)
        r.edit(REF, "func ReadConfig(path string) ([]byte, error) {\n\tb, err := os.ReadFile(path)\n\tif err != nil {\n\t\treturn nil, fmt.Errorf(\"ReadConfig",
               "func LoadPort(path string) ([]byte, error) {\n\tb, err := os.ReadFile(path)\n\tif err != nil {\n\t\treturn nil, fmt.Errorf(\"ReadConfig")
        self.fails(r, "case", "LoadPort", tasks=True)

    # tasks
    def test_tasks_fewer_than_three_and_a_rule_without_one(self):
        r = Row(self)
        r.drop(os.path.join(TASKS, T3))
        got = r.check(tasks=True)
        self.assertEqual(kinds(got), ["tasks"], got)
        self.assertTrue(any("at least 3" in f for f in got) and any("R3 has no use task" in f for f in got), got)

    def test_tasks_a_rule_without_one_when_there_are_enough(self):
        r = Row(self)
        r.drop(os.path.join(TASKS, T3))
        shutil.copytree(os.path.join(FIXTURE, TASKS, T3), os.path.join(r.skill, TASKS, "table-test-aimed-at-wrapping"))
        r.put(os.path.join(TASKS, "table-test-aimed-at-wrapping", "task.json"), '{"rule": "R1", "opens": true}')
        got = r.check(tasks=True)
        self.assertTrue(any("R3 has no use task" in f for f in got), got)

    def test_tasks_a_folder_named_by_a_number(self):
        r = Row(self)
        os.rename(os.path.join(r.skill, TASKS, T3), os.path.join(r.skill, TASKS, "3"))
        self.fails(r, "tasks", "task folder '3' is named by a number or a rule id", tasks=True)

    def test_tasks_a_folder_named_by_a_rule_id(self):
        r = Row(self)
        os.rename(os.path.join(r.skill, TASKS, T3), os.path.join(r.skill, TASKS, "r3-table-test"))
        self.fails(r, "tasks", "task folder 'r3-table-test' is named by a number or a rule id", tasks=True)

    def test_task_names(self):
        for name, want in (("3", "a number or a rule id"), ("12", "a number or a rule id"),
                           ("r3", "a number or a rule id"), ("R3", "a number or a rule id"),
                           ("table-test-r3", "a number or a rule id"),
                           ("Table-Test", "isn't a few lowercase words"), ("table_test", "isn't a few lowercase words"),
                           ("table test", "isn't a few lowercase words"), ("tabletest", "isn't a few lowercase words"),
                           ("table--test", "isn't a few lowercase words"), ("-table-test", "isn't a few lowercase words"),
                           (T1, None), (CTL, None), ("http-404-status", None), ("go-1-22-loops", None)):
            with self.subTest(name=name):
                got = check_reference.task_name(name)
                if want is None:
                    self.assertEqual(got, [])
                else:
                    self.assertEqual(len(got), 1, got)
                    self.assertIn(want, got[0])

    def test_tasks_no_control(self):
        r = Row(self)
        r.drop(os.path.join(TASKS, CTL))
        self.fails(r, "tasks", "no control task", tasks=True)

    def test_tasks_a_grader_that_passes_the_bad_output(self):
        r = Row(self)
        r.put(os.path.join(TASKS, T1, "grade.py"), 'print("FAILS: 0")\n')
        got = r.check(tasks=True)
        self.assertEqual(kinds(got), ["tasks"], got)
        self.assertTrue(any("doesn't fail its bad/" in f for f in got) and any("untouched files/" in f for f in got), got)

    def test_tasks_a_grader_that_fails_the_good_output(self):
        r = Row(self)
        r.put(os.path.join(TASKS, T1, "grade.py"), 'print("FAIL always")\nprint("FAILS: 1")\n')
        self.fails(r, "tasks", "doesn't pass its good/", tasks=True)

    def test_tasks_a_prompt_that_gives_the_rule_away(self):
        r = Row(self)
        r.put(os.path.join(TASKS, T1, "prompt.md"), "Implement LoadPort and start the message of a wrapped error with the name of the function.\n")
        self.fails(r, "tasks", "gives R1 away", tasks=True)

    def test_tasks_a_prompt_that_names_the_reference(self):
        r = Row(self)
        r.put(os.path.join(TASKS, T1, "prompt.md"), "Implement LoadPort as references/go.md says.\n")
        self.fails(r, "tasks", "names the reference", tasks=True)

    def test_tasks_a_long_prompt(self):
        r = Row(self)
        r.put(os.path.join(TASKS, T1, "prompt.md"), "word " * 151)
        self.fails(r, "tasks", "tiny", tasks=True)

    def test_tasks_a_control_that_needs_the_reference(self):
        r = Row(self)
        r.put(os.path.join(TASKS, CTL, "task.json"), '{"rule": "none", "opens": true}')
        self.fails(r, "tasks", "must not need the reference", tasks=True)

    def test_tasks_a_rule_task_that_does_not_need_the_reference(self):
        r = Row(self)
        r.put(os.path.join(TASKS, T1, "task.json"), '{"rule": "R1", "opens": false}')
        self.fails(r, "tasks", "must need the reference", tasks=True)

    def test_tasks_a_task_aimed_at_no_rule(self):
        r = Row(self)
        r.put(os.path.join(TASKS, T1, "task.json"), '{"rule": "R9", "opens": true}')
        got = r.check(tasks=True)
        self.assertTrue(any("must give a rule that exists" in f for f in got), got)

    def test_tasks_no_good_output(self):
        r = Row(self)
        r.drop(os.path.join(TASKS, T1, "good"))
        self.fails(r, "tasks", "no good/ output", tasks=True)

    def test_tasks_a_rule_task_without_a_bad_output(self):
        r = Row(self)
        r.drop(os.path.join(TASKS, T1, "bad"))
        self.fails(r, "tasks", "no bad/ output", tasks=True)

    def test_tasks_no_grader(self):
        r = Row(self)
        r.drop(os.path.join(TASKS, T1, "grade.py"))
        got = r.check(tasks=True)
        self.assertTrue(any("no grade.py" in f for f in got), got)

    # changes
    def changes(self, text, notes="- Name the loop variable tc.\n- Drop the slice rule.\n"):
        r = Row(self)
        n, c = os.path.join(r.dir, "notes.md"), os.path.join(r.dir, "changes.md")
        write(n, notes)
        write(c, text)
        return r, dict(notes=[n], changes=c)

    def test_changes_tied_to_each_note_pass(self):
        r, kw = self.changes('- "Name the loop variable tc.": R3 names it\n- "Drop the slice rule.": R3 no longer names the slice\n')
        self.assertEqual(r.check(**kw), [])

    def test_changes_a_line_in_the_wrong_form(self):
        r, kw = self.changes('- R3 changed\n- "Drop the slice rule.": done\n')
        self.fails(r, "changes", "isn't `- ", **kw)

    def test_changes_a_quote_not_in_the_notes(self):
        r, kw = self.changes('- "Name the loop variable tc.": done\n- "Drop the slice rule.": done\n- "Add a rule about maps.": added\n')
        self.fails(r, "changes", "is not in the notes", **kw)

    def test_changes_a_note_no_line_quotes(self):
        r, kw = self.changes('- "Name the loop variable tc.": done\n')
        self.fails(r, "changes", "no line quotes the note", **kw)


class Helpers(unittest.TestCase):
    def test_linter_names_skip_comments_and_structure(self):
        names = check_reference.linter_names(read(LINTERS))
        self.assertIn("errcheck", names)
        self.assertIn("context-as-argument", names)
        self.assertNotIn("enable", names)
        self.assertNotIn("function's", names)

    def test_the_script_prints_each_fail_then_fails_last(self):
        import subprocess
        import sys
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "check-reference.py"), FIXTURE, "go"],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertTrue(p.stdout.strip().split("\n")[-1].startswith("FAILS: "), p.stdout)
        self.assertIn("FAIL source", p.stdout)


if __name__ == "__main__":
    unittest.main()
