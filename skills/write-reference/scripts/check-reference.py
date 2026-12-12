#!/usr/bin/env python3
"""Check one reference file of a skill against write-reference's contract.

Usage: python3 check-reference.py <skill folder> <area> [--sources <name> ...] [--linters <config> ...]
                                  [--decisions <decisions.md>] [--notes <file> ...] [--changes <changes.md>]
  skill folder: <skills folder>/<name>/, holding SKILL.md and references/<area>.md
  area:         the reference's name: references/<area>.md, its use tasks in references/tests/<area>/<task>/
  --sources:    each source as the caller named it, a file path or a URL; the only place a rule may come from
  --linters:    the skill's linter config files; a rule one of them already checks is not repeated
  --decisions:  the decisions.md beside the reference; a rule may take its answered question as its source
  --notes, --changes: when revising, the notes that came back (files, one note a line) and changes.md

The reference's form, which is checked:
  # <title>
  Read when: <when the file is needed>
  ## Contents                       only when the file is over 100 lines: one entry per other `##` heading, in order
  ## <section>
  **R<n>. <the rule, on one line>**
  Source: <a source's name>, "<words from it>"      the words only when the source is a file that can be read
  Good:
  ```<language>
  ...
  ```
  Bad:
  ```<language>
  ...
  ```
  ## Old patterns                   optional: old ways, in any words, no rules

Fails, each printed as `FAIL <kind>: <what>`:
  form      no title, no `Read when:` line, other text outside a rule or section, a section with no rules, a rule line
            that isn't one line `**R<n>. <rule>**`, an id used twice
  link      the skill loads its references by a script, never a read line: SKILL.md has no step running
            scripts/guides.sh with the area and when to run it (a line in `## In`/`## Out` or before the first section
            is not a step), or still has a read line for references/<area>.md; or the skill has no scripts/guides.sh,
            it isn't executable, a second guides script sits beside it, or `scripts/guides.sh <area>` (run here,
            read-only) doesn't print references/<area>.md
  depth     the reference links to, or names, another reference file or any other markdown file by a link
  toc       over 100 lines with no `## Contents`, or Contents entries that aren't the file's other `##` headings
  rule      a rule without a good example, a bad example (each a code block, not empty, the two different) or a Source
  source    a rule whose Source names none of the sources the caller gave (or a decisions.md answer), or whose quote is
            not in the source file
  linter    a rule that names a rule of a linter config (a key or list item of it, whole words)
  time      wording that dates the file (currently, latest, a year, soon, ...) outside `## Old patterns`
  case      the reference names something one of its use tasks defines or quotes
  tasks     the use tasks: at least 3 for rules, each aimed at an existing rule and every rule with one, one control
            outside the area; each folder named for what it checks, a few lowercase words joined by `-`, never a
            number or a rule id; each with prompt.md (short, never giving the rule away), task.json, grade.py and a good/
            output the grader passes; a rule task also a bad/ output and the untouched files/, which the grader fails
  changes   changes.md that isn't `- "<a note's words>": <what changed>` per line, quotes that aren't in the notes, or
            a note no line quotes
Prints each FAIL, then `FAILS: <n>` last; exits 1 when n > 0.

A use task is references/tests/<area>/<task>/, <task> a few lowercase words joined by `-` saying what it checks
(e.g. wrapped-error-names-function; the control control-<what it is>): prompt.md, task.json
{"rule": "R<n>" | "none", "opens": true | false}, grade.py (`python3 grade.py <work folder>` prints `FAIL <what>`
lines, then `FAILS: <n>`; 0 means the rule is followed), files/ (what the work starts from), good/ and bad/ (only the
files an output changes or adds, laid over files/ to grade).
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

RULE = re.compile(r"^\*\*R(\d+)\. (.+?)\*\*\s*$")
SPECIAL = ("Contents", "Old patterns")
WHEN = re.compile(r"\b(before|when|whenever|if|while|after|once)\b", re.I)
TIME = re.compile(r"\b(currently|at the moment|as of|latest|newest|recently|nowadays|upcoming|soon|today|this year|"
                  r"new in|not yet|for now|will be deprecated|will soon)\b|\b(?:19|20)\d\d\b", re.I)
STOP = {"enable", "disable", "linters", "linter", "settings", "issues", "exclude", "rules", "rule", "severity", "version",
        "default", "true", "false", "timeout", "enabled", "disabled", "presets", "paths", "files", "extends", "plugins",
        "options", "config", "level", "tests", "false", "check", "checks", "output", "format", "which", "other",
        "include", "ignore", "select", "extend", "arguments", "exclude-rules", "run", "max-issues-per-linter"}
DEF = re.compile(r"\b(?:func|def|class|type|struct|interface|const|let|var|function|fn|enum|trait)\s+"
                 r"(?:\([^)]*\)\s*)?([A-Za-z_]\w{4,})")
_SANDBOX = []


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def norm(s):
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    return re.sub(r"\s+", " ", s).strip().lower()


def parse(text):
    """The reference as the checker reads it: title, read-when line, sections in order, and each rule."""
    lines = text.split("\n")
    out = {"lines": len(lines), "title": None, "read_when": None, "sections": [], "rules": [], "fails": [], "stray": []}
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and re.match(r"^# \S", lines[i]):
        out["title"] = lines[i][2:].strip()
        i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and re.match(r"^Read when: \S", lines[i]):
        out["read_when"] = lines[i]
        i += 1
    cur, fence = None, False
    body = []
    for n in range(i, len(lines)):
        line = lines[n]
        if line.startswith("```"):
            fence = not fence
        if not fence and not line.startswith("```") and re.match(r"^## \S", line):
            cur = {"name": line[3:].strip(), "body": [], "line": n + 1}
            out["sections"].append(cur)
        elif cur is None:
            if line.strip():
                out["stray"].append(line)
        else:
            cur["body"].append(line)
    for sec in out["sections"]:
        if sec["name"] not in SPECIAL:
            rules(sec, out)
    return out


def rules(sec, out):
    body, i, rule = sec["body"], 0, None
    count = 0
    while i < len(body):
        line = body[i]
        m = RULE.match(line)
        if not line.strip():
            i += 1
        elif m:
            rule = {"id": f"R{m.group(1)}", "text": m.group(2), "section": sec["name"], "source": None,
                    "good": None, "bad": None}
            out["rules"].append(rule)
            count += 1
            i += 1
        elif line.startswith("**R"):
            out["fails"].append(f"form: {line[:60]!r} isn't a rule on one line, `**R<n>. <rule>**`")
            i += 1
        elif rule and line.startswith("Source: "):
            rule["source"] = line[8:].strip()
            i += 1
        elif rule and line in ("Good:", "Bad:"):
            key = line[:-1].lower()
            j = i + 1
            while j < len(body) and not body[j].strip():
                j += 1
            if j < len(body) and body[j].startswith("```"):
                k = j + 1
                code = []
                while k < len(body) and not body[k].startswith("```"):
                    code.append(body[k])
                    k += 1
                rule[key] = "\n".join(code)
                i = k + 1
            else:
                i += 1
        else:
            out["fails"].append(f"form: text outside a rule in `## {sec['name']}`: {line.strip()[:60]!r}")
            i += 1
    if count == 0:
        out["fails"].append(f"form: section `## {sec['name']}` has no rules")


def prose(text):
    """(line number, line) for every line outside code blocks and outside `## Old patterns`."""
    out, fence, old = [], False, False
    for n, line in enumerate(text.split("\n"), 1):
        if line.startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        if re.match(r"^## \S", line):
            old = line[3:].strip() == "Old patterns"
        if not old:
            out.append((n, line))
    return out


def linter_names(text):
    names = set()
    clean = "\n".join(re.sub(r"(^|\s)(#|//).*$", "", l) for l in text.split("\n"))
    for tok in re.findall(r"[A-Za-z][\w.-]*[A-Za-z0-9]", clean):
        t = tok.lower()
        if len(t) >= 5 and t not in STOP:
            names.add(t)
    return names


def names_in(rule_text, name):
    t = rule_text.lower()
    if re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", t):
        return True
    parts = [p for p in re.split(r"[-_]", name) if len(p) >= 3]
    return ("-" in name or "_" in name) and len(parts) >= 2 and all(re.search(r"\b" + re.escape(p) + r"\b", t) for p in parts)


def source_hit(line, sources):
    low = line.lower()
    for s in sources:
        if s.lower() in low or os.path.basename(s.rstrip("/")).lower() in low:
            return s
    return None


def check_rules(ref, args):
    fails = []
    seen = set()
    decided = decisions_answered(args.get("decisions"))
    for r in ref["rules"]:
        if r["id"] in seen:
            fails.append(f"form: rule id {r['id']} is used twice")
        seen.add(r["id"])
        for key, label in (("good", "good example"), ("bad", "bad example")):
            if r[key] is None:
                fails.append(f"rule: {r['id']} has no {label}, a code block after `{key.capitalize()}:`")
            elif not r[key].strip():
                fails.append(f"rule: {r['id']}'s {key} example is empty")
        if r["good"] is not None and r["bad"] is not None and norm(r["good"]) == norm(r["bad"]):
            fails.append(f"rule: {r['id']}'s good and bad examples are the same")
        if not r["source"]:
            fails.append(f"rule: {r['id']} has no `Source:` line")
        else:
            m = re.match(r"decisions\.md (Q\d+)\b", r["source"])
            if m:
                if m.group(1) not in decided:
                    fails.append(f"source: {r['id']} names {m.group(1)}, which decisions.md has not answered")
            else:
                s = source_hit(r["source"], args["sources"])
                if not s:
                    fails.append(f"source: {r['id']}'s source {r['source'][:50]!r} names none of the sources given")
                elif os.path.isfile(s):
                    q = re.search(r'"([^"]{3,})"', r["source"].replace("“", '"').replace("”", '"'))
                    if not q:
                        fails.append(f"source: {r['id']} gives no quote from {os.path.basename(s)}")
                    elif norm(q.group(1)) not in norm(read(s)):
                        fails.append(f"source: {r['id']}'s quote {q.group(1)[:50]!r} is not in {os.path.basename(s)}")
        for cfg in args["linters"]:
            for name in sorted(linter_names(read(cfg))):
                if names_in(r["text"], name):
                    fails.append(f"linter: {r['id']} repeats the linter rule {name!r} ({os.path.basename(cfg)})")
                    break
    return fails


def decisions_answered(path):
    out = set()
    if path:
        for m in re.finditer(r"^### (Q\d+)\n(?:.*\n)*?Status: answered", read(path), re.M):
            out.add(m.group(1))
    return out


def check_toc(ref):
    names = [s["name"] for s in ref["sections"] if s["name"] != "Contents"]
    toc = [s for s in ref["sections"] if s["name"] == "Contents"]
    if not toc:
        return ["toc: over 100 lines and no `## Contents`"] if ref["lines"] > 100 else []
    entries = []
    for line in toc[0]["body"]:
        if line.strip():
            m = re.match(r"^\s*(?:[-*]|\d+\.)\s+(?:\[(.+?)\]\(.*?\)|(.+?))\s*$", line)
            entries.append((m.group(1) or m.group(2)).strip() if m else line.strip())
    if [e.lower() for e in entries] != [n.lower() for n in names]:
        return [f"toc: Contents lists {entries}, the file's other `##` headings are {names}"]
    return []


def check_depth(text, area):
    fails = []
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        base = target.split("#", 1)[0]
        if base and not re.match(r"\w+://", base) and base.lower().endswith((".md", ".markdown")):
            fails.append(f"depth: links to {target}; a reference links to no other file")
    for ref in re.findall(r"references/[\w./-]+\.md", text):
        if os.path.basename(ref) != f"{area}.md":
            fails.append(f"depth: names {ref}; a reference names no other reference")
    return fails


GUIDES = "scripts/guides.sh"


def check_link(skill, area):
    """The reference is loaded by a script, never by a read line: a step runs scripts/guides.sh with the area, and the
    script prints references/<area>.md."""
    section, lines, places, reads = "", [], [], []
    word = re.compile(r"(?<![\w-])" + re.escape(area) + r"(?![\w-])", re.I)
    for l in read(os.path.join(skill, "SKILL.md")).split("\n"):
        m = re.match(r"^##\s+(.+?)\s*$", l)
        if m:
            section = m.group(1).strip().lower()
        if GUIDES in l and word.search(l):
            lines.append(l)
            places.append(section)
        if f"references/{area}.md" in l and re.search(r"\bread\b", l, re.I):
            reads.append(l)
    if not lines:
        return [f"link: SKILL.md has no step that runs {GUIDES} with the area `{area}`"]
    if not any(WHEN.search(l) for l in lines):
        return [f"link: SKILL.md's line running {GUIDES} for `{area}` doesn't say when to run it"]
    # a step is where the work is done: a line in `## In` (a list of inputs), `## Out` or before any section is not one
    if all(p in ("", "in", "out") for p in places):
        return [f"link: SKILL.md's only line running {GUIDES} for `{area}` is "
                f"{'in `## ' + places[0].title() + '`' if places[0] else 'before the first section'}, "
                f"not a step; put it in the step before the work the reference is for"]
    if reads:
        return [f"link: SKILL.md still has a read line for references/{area}.md; the script loads it, a read line is skipped"]
    return check_script(skill, area)


def check_script(skill, area):
    """scripts/guides.sh: one per skill, runnable, printing references/<area>.md for the area."""
    script = os.path.join(skill, "scripts", "guides.sh")
    others = [os.path.basename(p) for p in glob.glob(os.path.join(skill, "scripts", "guide*"))
              if os.path.abspath(p) != os.path.abspath(script)]
    if others:
        return [f"link: a second guides script {others[0]!r}; the skill has one {GUIDES}, shared by all its references"]
    if not os.path.isfile(script):
        return [f"link: the skill has no {GUIDES}"]
    if not os.access(script, os.X_OK):
        return [f"link: {GUIDES} is not executable"]
    try:
        p = subprocess.run(sandbox() + ["bash", os.path.abspath(script), area], capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return [f"link: `{GUIDES} {area}` timed out"]
    if p.returncode != 0 or norm(read(os.path.join(skill, "references", f"{area}.md"))) not in norm(p.stdout):
        return [f"link: `{GUIDES} {area}` doesn't print references/{area}.md (exit {p.returncode})"]
    return []


def check_time(ref, text):
    fails = []
    for n, line in prose(text):
        if line.startswith("Source: "):
            continue
        m = TIME.search(line)
        if m:
            fails.append(f"time: line {n} says {m.group(0)!r}: a reference says what holds, not when")
    return fails


def sandbox():
    if not _SANDBOX:
        cmd = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--unshare-all", "--die-with-parent"]
        try:
            ok = subprocess.run(cmd + ["true"], capture_output=True, timeout=10).returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        _SANDBOX.append(cmd if ok else [])
    return _SANDBOX[0]


def grade(grade_py, folder):
    """The grader's last line, run read-only and offline where bwrap works: `FAILS: <n>`, or what went wrong."""
    cmd = sandbox() + [sys.executable, "-I", os.path.abspath(grade_py), folder]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return "timeout"
    lines = (p.stdout or "").strip().split("\n")
    return lines[-1] if lines and lines[-1].startswith("FAILS: ") else f"no FAILS line ({(p.stderr or '')[-80:].strip()})"


def laid(task, over):
    tmp = tempfile.mkdtemp(prefix="grade-")
    for part in ("files", over):
        src = os.path.join(task, part)
        if part and os.path.isdir(src):
            shutil.copytree(src, tmp, dirs_exist_ok=True)
    return tmp


def case_tokens(tasks_dir, sources_text):
    found = {}
    for task in sorted(glob.glob(os.path.join(tasks_dir, "*"))):
        label = os.path.basename(task)
        toks = set()
        for path in glob.glob(os.path.join(task, "**", "*"), recursive=True):
            rel = os.path.relpath(path, task)
            if not os.path.isfile(path) or os.path.getsize(path) > 60000 or rel == "grade.py":
                continue
            t = read(path)
            if rel == "prompt.md":
                toks |= {q for q in re.findall(r'"([^"\n]{6,80})"', t) if len(q.split()) >= 2}
                toks |= set(re.findall(r"\b([A-Z][a-z]+(?: [A-Z][a-z]+)+)\b", t))
            elif rel.split(os.sep)[0] in ("files", "good", "bad"):
                toks |= set(DEF.findall(t))
        for t in toks:
            if t.lower() not in sources_text:
                found.setdefault(t, label)
    return found


def check_case(ref_text, tasks_dir, sources):
    if not os.path.isdir(tasks_dir):
        return []
    src = norm(" ".join(read(s) for s in sources if os.path.isfile(s)))
    low = ref_text.lower()
    return [f"case: names {t!r}, which use task {label} defines or quotes: a reference speaks for every case"
            for t, label in sorted(case_tokens(tasks_dir, src).items())
            if re.search(r"(?<![\w])" + re.escape(t.lower()) + r"(?![\w])", low)]


TASK_NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)+")


def task_name(n):
    """A use task's folder is named for what it checks, a few lowercase words joined by `-`; never a number or a rule
    id, which says nothing of what is inside (the rule id goes only in task.json)."""
    if re.fullmatch(r"\d+", n) or any(re.fullmatch(r"r\d+", w) for w in n.lower().split("-")):
        return [f"tasks: task folder {n!r} is named by a number or a rule id: name it for what it checks, "
                "a few lowercase words joined by `-` (the rule id goes only in task.json)"]
    if not TASK_NAME.fullmatch(n):
        return [f"tasks: task folder {n!r} isn't a few lowercase words joined by `-` saying what it checks"]
    return []


def check_tasks(tasks_dir, ref, area):
    fails = []
    task_dirs = sorted(d for d in glob.glob(os.path.join(tasks_dir, "*")) if os.path.isdir(d))
    ids = {r["id"]: r for r in ref["rules"]}
    aimed, controls, rule_tasks = set(), 0, 0
    for d in task_dirs:
        n = os.path.basename(d)
        fails += task_name(n)
        prompt =read(os.path.join(d, "prompt.md")).strip()
        grade_py = os.path.join(d, "grade.py")
        meta = {}
        try:
            meta = json.loads(read(os.path.join(d, "task.json")))
        except ValueError:
            pass
        rule, opens = meta.get("rule"), meta.get("opens")
        if not prompt:
            fails.append(f"tasks: task {n} has no prompt.md")
        if not os.path.isfile(grade_py):
            fails.append(f"tasks: task {n} has no grade.py")
        if not isinstance(opens, bool) or not (rule == "none" or rule in ids):
            fails.append(f"tasks: task {n}'s task.json must give a rule that exists (or \"none\") and opens true or false")
            continue
        if not os.path.isdir(os.path.join(d, "good")):
            fails.append(f"tasks: task {n} has no good/ output")
        if len(prompt.split()) > 150:
            fails.append(f"tasks: task {n}'s prompt is over 150 words: a use task is tiny")
        if re.search(r"references/|\b" + re.escape(area) + r"\.md\b", prompt):
            fails.append(f"tasks: task {n}'s prompt names the reference")
        if rule == "none":
            controls += 1
            if opens:
                fails.append(f"tasks: control task {n} must not need the reference (opens false)")
        else:
            rule_tasks += 1
            aimed.add(rule)
            if not opens:
                fails.append(f"tasks: task {n} aims at {rule} so it must need the reference (opens true)")
            if overlap(prompt, ids[rule]["text"]):
                fails.append(f"tasks: task {n}'s prompt gives {rule} away: it repeats the rule's words")
            if not os.path.isdir(os.path.join(d, "bad")):
                fails.append(f"tasks: task {n} has no bad/ output")
        if not os.path.isfile(grade_py):
            continue
        for over, want_pass, what in (("good", True, "good/ output"),
                                      ("bad", False, "bad/ output"), ("", False, "untouched files/")):
            if rule == "none" and not want_pass:
                continue
            if over and not os.path.isdir(os.path.join(d, over)):
                continue
            tmp = laid(d, over)
            last = grade(grade_py, tmp)
            shutil.rmtree(tmp, ignore_errors=True)
            if want_pass and last != "FAILS: 0":
                fails.append(f"tasks: task {n}'s grader doesn't pass its {what}: {last}")
            if not want_pass and not re.fullmatch(r"FAILS: [1-9]\d*", last):
                fails.append(f"tasks: task {n}'s grader doesn't fail its {what}: {last}")
    if rule_tasks < 3:
        fails.append(f"tasks: {rule_tasks} use tasks aimed at a rule, at least 3 needed")
    if controls < 1:
        fails.append("tasks: no control task (rule \"none\", opens false) outside the area")
    for rid in ids:
        if rid not in aimed:
            fails.append(f"tasks: {rid} has no use task")
    return fails


def overlap(a, b, n=4):
    wa, wb = re.findall(r"[a-z0-9']+", a.lower()), re.findall(r"[a-z0-9']+", b.lower())
    grams = {tuple(wb[i:i + n]) for i in range(len(wb) - n + 1)}
    return any(tuple(wa[i:i + n]) in grams for i in range(len(wa) - n + 1))


def check_changes(changes, notes):
    text = read(changes)
    note_lines = [norm(l.lstrip("-* ").strip()) for f in notes for l in read(f).split("\n") if l.strip()]
    note_all = " ".join(note_lines)
    fails, quotes = [], []
    for l in text.split("\n"):
        if not l.strip():
            continue
        m = re.match(r'^- "(.+?)": (\S.*)$', l.replace("“", '"').replace("”", '"'))
        if not m:
            fails.append(f"changes: {l[:60]!r} isn't `- \"<the note's words>\": <what changed>`")
            continue
        q = norm(m.group(1))
        quotes.append(q)
        if q not in note_all:
            fails.append(f"changes: {m.group(1)[:50]!r} is not in the notes")
    for n in note_lines:
        if not any(q in n and len(q) * 2 >= len(n) or n in q for q in quotes):
            fails.append(f"changes: no line quotes the note {n[:50]!r}")
    return fails


def check(folder, area, args):
    skill_md = os.path.join(folder, "SKILL.md")
    path = os.path.join(folder, "references", f"{area}.md")
    if not os.path.isfile(path):
        return [f"form: no references/{area}.md in {folder}"]
    text = read(path)
    ref = parse(text)
    fails = list(ref["fails"])
    if not ref["title"]:
        fails.append("form: no `# <title>` first line")
    if not ref["read_when"]:
        fails.append("form: no `Read when: <when>` line after the title")
    fails += [f"form: text before the first section: {l.strip()[:60]!r}" for l in ref["stray"]]
    fails += check_rules(ref, args)
    fails += check_toc(ref)
    fails += check_depth(text, area)
    fails += check_link(folder, area)
    fails += check_time(ref, text)
    tasks_dir = os.path.join(folder, "references", "tests", area)
    fails += check_case(text, tasks_dir, args["sources"])
    fails += check_tasks(tasks_dir, ref, area)
    if args.get("changes"):
        fails += check_changes(args["changes"], args["notes"])
    return fails


def parse_args(argv):
    args = {"sources": [], "linters": [], "notes": [], "decisions": None, "changes": None}
    pos, key = [], None
    for a in argv:
        if a in ("--sources", "--linters", "--notes", "--decisions", "--changes"):
            key = a[2:]
        elif key:
            if isinstance(args[key], list):
                args[key].append(a)
            else:
                args[key] = a
        else:
            pos.append(a)
    return pos, args


if __name__ == "__main__":
    pos, args = parse_args(sys.argv[1:])
    if len(pos) != 2:
        print(__doc__)
        sys.exit(2)
    fails = check(pos[0], pos[1], args)
    for f in fails:
        print(f"FAIL {f}")
    print(f"FAILS: {len(fails)}")
    sys.exit(1 if fails else 0)
