#!/usr/bin/env python3
"""Finish a reference: run every check, build the decision page, and print the reply's fixed lines.

Usage: python3 finish.py <skill folder> <area> <folder> [--sources <name> ...] [--linters <config> ...]
                         [--notes <file> ...]
  skill folder: holds SKILL.md and references/<area>.md
  area:         the reference's name
  folder:       holds decisions.md, and changes.md when revising; decide.html is built there
  --sources, --linters, --notes: as for check-reference.py

Runs, in order, each as its own command would:
  check-reference.py <skill folder> <area> --sources ... --linters ... --decisions <folder>/decisions.md
                     [--notes ... --changes <folder>/changes.md]     changes.md is checked when it is there
  decisions.py check <folder>/decisions.md                           when the file is there
  decisions.py page <folder>/decisions.md <folder>/decide.html       the page, built every run
Prints what failed first, one `FAIL <script>: <what>` line each, then the reply's fixed lines:
  Files: <skill folder>/references/<area>.md
  Publish: decide.html with the db capability      when decisions.md holds an open question
  Publish: nothing to decide                       when it holds none, or there is no decisions.md
  <Q<n>>: <Question> Pick: <Pick>                  one per open question, in file order
  Tasks: <n> use tasks in references/tests/<area>/
  check-reference.py: <its last line>
  decisions.py check: <its last line>              when decisions.md is there
  Ready: yes | no                                  yes only when every check passes
Exits 1 when a check's last line isn't `FAILS: 0`, or a step fails.
It is the last thing run: after any change to the reference, a task or decisions.md, run it again.
"""
import contextlib
import glob
import importlib.util
import io
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK_PY = os.path.join(HERE, "check-reference.py")
DECISIONS_PY = os.path.join(HERE, "decisions.py")


def run(script, *args):
    """Run a script as its own command would, in this process: (exit code, its output lines)."""
    out, argv, code = io.StringIO(), sys.argv, 0
    sys.argv = [script, *args]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            runpy.run_path(script, run_name="__main__")
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        if isinstance(e.code, str):
            out.write(e.code + "\n")
    except Exception as e:  # a script that crashes fails its step, with the error as its last line
        out.write(f"{type(e).__name__}: {e}\n")
        code = 1
    finally:
        sys.argv = argv
    return code, out.getvalue().splitlines()


def items(path):
    """Every question in decisions.md that is open, in file order; [] when it can't be read."""
    spec = importlib.util.spec_from_file_location("decisions", DECISIONS_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    try:
        with open(path, encoding="utf-8") as f:
            d = mod.parse(f.read())
    except OSError:
        return []
    return [i for i in d["proposals"] + d["questions"] if i.get("Status") == "open"]


def finish(folder_skill, area, folder, sources, linters, notes):
    """(the lines to print, whether every step passed)."""
    decisions = os.path.join(folder, "decisions.md")
    changes = os.path.join(folder, "changes.md")
    fails, lasts, ok = [], {}, True
    steps = [("check-reference.py", CHECK_PY, [folder_skill, area, "--sources", *sources, "--linters", *linters]
              + (["--decisions", decisions] if os.path.isfile(decisions) else [])
              + (["--notes", *notes, "--changes", changes] if os.path.isfile(changes) else []), "FAILS: 0")]
    if os.path.isfile(decisions):
        steps.append(("decisions.py check", DECISIONS_PY, ["check", decisions], "FAILS: 0"))
    for name, script, args, passed in steps:
        code, lines = run(script, *args)
        last = lines[-1] if lines else "no output"
        fails += [f"FAIL {name}: {l[5:] if l.startswith('FAIL ') else l}" for l in lines[:-1] if l.startswith("FAIL ")]
        if code != 0 or last != passed:
            ok = False
            if not last.startswith("FAILS: "):
                fails.append(f"FAIL {name}: {last}")
        lasts[name] = f"{name}: {last}"
    if os.path.isfile(decisions):
        code, lines = run(DECISIONS_PY, "page", decisions, os.path.join(folder, "decide.html"))
        if code not in (0, 1):  # the page's FAILs are decisions.md's form, which decisions.py check reports
            fails.append(f"FAIL decisions.py page: {lines[-1] if lines else 'no output'}")
            ok = False
    opened = items(decisions)
    tasks = len([d for d in glob.glob(os.path.join(folder_skill, "references", "tests", area, "*")) if os.path.isdir(d)])
    out = fails + [f"Files: {os.path.join(folder_skill, 'references', area + '.md')}",
                   "Publish: decide.html with the db capability" if opened else "Publish: nothing to decide"]
    out += [f"{i['id']}: {i.get('Proposal') or i.get('Question', '')} Pick: {i.get('Pick', '')}" for i in opened]
    out += [f"Tasks: {tasks} use tasks in references/tests/{area}/", lasts["check-reference.py"]]
    out += [lasts["decisions.py check"]] if "decisions.py check" in lasts else []
    out += ["Ready: yes" if ok else "Ready: no"]
    return out, ok


def split(argv):
    pos, flags, key = [], {"--sources": [], "--linters": [], "--notes": []}, None
    for a in argv:
        if a in flags:
            key = a
        elif key:
            flags[key].append(a)
        else:
            pos.append(a)
    return pos, flags


if __name__ == "__main__":
    pos, flags = split(sys.argv[1:])
    if len(pos) != 3:
        print(__doc__)
        sys.exit(2)
    lines, ok = finish(pos[0], pos[1], pos[2], flags["--sources"], flags["--linters"], flags["--notes"])
    print("\n".join(lines))
    sys.exit(0 if ok else 1)
