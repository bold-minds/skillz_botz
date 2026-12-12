#!/usr/bin/env python3
"""Grade the use runs of one reference and say which rules earn their place.

Usage: python3 use_results.py <results folder> <skill folder> <area> [<task> ...]
       python3 use_results.py --load <results folder> <skill folder> <area>
       python3 use_results.py --tasks <skill folder> <area>
  results folder: use.sh's, holding <task>/<arm>/try-<k>/{work/, transcript.jsonl}, arm `with` or `without`
                  (and, for --load, load/<task>/try-<k>/transcript.jsonl)
  skill folder:   holds references/tests/<area>/<task>/ (task.json, grade.py)
  task:           a use task's folder name, a few lowercase words joined by `-` saying what it checks (never a
                  number or a rule id; the rule is in its task.json); only these tasks are graded (a run of some
                  tasks); none given means every task
Tasks are taken in rule order (R1's first), the controls last. --tasks prints `<task> <rule>` for each, in that order.

Rule runs. The with arm got the task and the rules the served skill's guides script prints for the area; the without
arm got the task alone. Every try's output is graded by the task's own grade.py (`FAILS: 0` means the rule is
followed). A rule task passes only when
  - every with-reference try follows the rule, and
  - some without-reference try does not follow it.
Otherwise it is `FAIL` (the rule isn't followed with the reference), or, when both arms follow the rule in every try:
  - `CUT` on 3 or more tries per arm: the rule adds nothing;
  - `WAIT` on fewer: `both followed in <n> of <n> tries; run 3 before cutting`. It is not a pass, and not a cut.
A control task (rule `none`) passes when every try, with and without, is graded `FAILS: 0`.
Prints one line for each task, then, in this order:
  Cut: <rule>, <rule>      the rules both arms follow in every one of 3 or more tries; only when there are any
  Cost: $<n>               the sum of every session's reported cost
  FAILS: <n>               tasks that are FAIL or CUT, last

Loading check (--load). One session with the whole served skill did a rule task, one the control (use.sh --load). The
rule task's transcript must show a Bash call running the guides script with the area (the skill's step loaded the
rules), the control's must not. Prints one line for each, then `Cost:` and `FAILS: <n>`.
"""
import glob
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = load("check_reference", os.path.join(HERE, "check-reference.py"))
transcript = load("transcript", os.path.join(HERE, "transcript.py"))


def tries(results, task, arm):
    return sorted(glob.glob(os.path.join(results, task, arm, "try-*")))


def graded(grade_py, try_dir):
    """Whether the output follows the rule (the task's grade.py prints `FAILS: 0`)."""
    work = os.path.join(try_dir, "work")
    if not os.path.isdir(work):
        return False
    return check.grade(grade_py, work) == "FAILS: 0"


def rule_of(base, task):
    try:
        with open(os.path.join(base, task, "task.json"), encoding="utf-8") as f:
            return json.load(f).get("rule")
    except (OSError, ValueError):
        return None


def ordered(base):
    """The use tasks in <base>, each a folder named for what it checks: rule tasks by rule number, then the controls."""
    def key(task):
        rule = rule_of(base, task) or ""
        num = int(rule[1:]) if rule[:1] == "R" and rule[1:].isdigit() else float("inf")
        return (rule == "none", num, task)
    return sorted((d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))), key=key)


CUT_TRIES = 3


def verdicts(results, skill, area, only=None):
    """(lines, number of tasks not passing, the rules to cut, the cost). `only`: the task names to grade, or all."""
    base = os.path.join(skill, "references", "tests", area)
    lines, bad, cut, cost = [], 0, [], 0.0
    for task in (t for t in ordered(base) if not only or t in only):
        rule = rule_of(base, task)
        grade_py = os.path.join(base, task, "grade.py")
        got = {}
        for arm in ("with", "without"):
            runs = tries(results, task, arm)
            got[arm] = [graded(grade_py, r) for r in runs]
            cost += sum(transcript.cost(os.path.join(r, "transcript.jsonl")) for r in runs)
        wf, nf = got["with"], got["without"]
        if not wf or not nf:
            verdict = "FAIL: a run is missing"
        elif rule == "none":
            verdict = "PASS" if all(wf + nf) else "FAIL: the output is wrong"
        elif not all(wf):
            verdict = "FAIL: the rule isn't followed with the reference"
        elif all(nf) and len(nf) >= CUT_TRIES and len(wf) >= CUT_TRIES:
            verdict = "CUT: the rule is followed without the reference in every try, so it adds nothing"
            cut.append(rule)
        elif all(nf):
            verdict = f"WAIT: both followed in {len(nf)} of {len(nf)} tries; run {CUT_TRIES} before cutting"
        else:
            verdict = "PASS"
        if not verdict.startswith("PASS"):
            bad += 1
        lines.append(f"{task}: {rule}: with {sum(wf)}/{len(wf)} follow, without {sum(nf)}/{len(nf)} follow "
                     f"-> {verdict}")
    return lines, bad, cut, cost


def loading(results, skill, area):
    """(lines, number not passing, the cost) of the loading check: use.sh --load's sessions in <results>/load/<task>/."""
    base = os.path.join(skill, "references", "tests", area)
    lines, bad, cost = [], 0, 0.0
    seen = {"rule": False, "none": False}
    for task in ordered(base):
        runs =sorted(glob.glob(os.path.join(results, "load", task, "try-*")))
        if not runs:
            continue
        rule = rule_of(base, task)
        ran = [transcript.ran(os.path.join(r, "transcript.jsonl"), "guides.sh", area) for r in runs]
        cost += sum(transcript.cost(os.path.join(r, "transcript.jsonl")) for r in runs)
        if rule == "none":
            seen["none"] = True
            ok = not any(ran)
            what = "the guides script was not run for a task outside the area"
            miss = "the guides script ran for a task outside the area"
        else:
            seen["rule"] = True
            ok = all(ran)
            what = f"the guides script ran with {area}"
            miss = f"the guides script did not run with {area}"
        bad += 0 if ok else 1
        lines.append(f"load {task}: {rule}: script ran {sum(ran)}/{len(ran)} -> " + ("PASS: " + what if ok else "FAIL: " + miss))
    for kind, label in (("rule", "a rule task"), ("none", "the control task")):
        if not seen[kind]:
            bad += 1
            lines.append(f"load: FAIL: a run is missing for {label}")
    return lines, bad, cost


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--tasks"]:
        if len(args) != 3:
            print(__doc__)
            sys.exit(2)
        base = os.path.join(args[1], "references", "tests", args[2])
        for task in ordered(base):
            print(task, rule_of(base, task))
        sys.exit(0)
    if args[:1] == ["--load"]:
        if len(args) != 4:
            print(__doc__)
            sys.exit(2)
        lines, bad, cost = loading(*args[1:4])
        print("\n".join(lines))
        print(f"Cost: ${cost:.4f}")
        print(f"FAILS: {bad}")
        sys.exit(1 if bad else 0)
    if len(args) < 3:
        print(__doc__)
        sys.exit(2)
    lines, bad, cut, cost = verdicts(*args[:3], only=args[3:])
    print("\n".join(lines))
    if cut:
        print("Cut: " + ", ".join(cut))
    print(f"Cost: ${cost:.4f}")
    print(f"FAILS: {bad}")
    sys.exit(1 if bad else 0)
