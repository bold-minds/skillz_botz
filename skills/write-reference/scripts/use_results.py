#!/usr/bin/env python3
"""Grade the use runs of one reference and say which rules earn their place.

Usage: python3 use_results.py <results folder> <skill folder> <area> [<task> ...]
  results folder: use.sh's, holding <task>/<arm>/try-<k>/{work/, transcript.jsonl}, arm `with` or `without`
  skill folder:   holds references/tests/<area>/<task>/ (task.json, grade.py)
  task:           only these tasks are graded (a run of some tasks); none given means every task

For each task, every try's output is graded by the task's own grade.py (`FAILS: 0` means the rule is followed) and
its transcript is read for whether the skill's guides script ran for the area (a Bash call running
scripts/guides.sh with <area>: the reference is loaded by the script, so that is how it is read). A rule task passes only
when
  - every with-reference try follows the rule,
  - the script ran in every with-reference try (the task needed it), and
  - some without-reference try does not follow it.
Otherwise it is `FAIL` (the rule isn't followed with the reference, or the script didn't run), or, when both arms
follow the rule in every try:
  - `CUT` on 3 or more tries per arm: the rule adds nothing;
  - `WAIT` on fewer: `both followed in <n> of <n> tries; run 3 before cutting`. It is not a pass, and not a cut.
A control task (rule `none`) passes when every try, with and without, is graded `FAILS: 0` and the script never ran.
Prints one line for each task, then, in this order:
  Cut: <rule>, <rule>      the rules both arms follow in every one of 3 or more tries; only when there are any
  Cost: $<n>               the sum of every session's reported cost
  FAILS: <n>               tasks that are FAIL or CUT, last
"""
import glob
import importlib.util
import json
import os
import re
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


CUT_TRIES = 3


def verdicts(results, skill, area, only=None):
    """(lines, number of tasks not passing, the rules to cut, the cost). `only`: the task ids to grade, or all."""
    base = os.path.join(skill, "references", "tests", area)
    lines, bad, cut, cost = [], 0, [], 0.0
    for task in sorted((d for d in os.listdir(base) if d.isdigit() and (not only or d in only)), key=int):
        try:
            with open(os.path.join(base, task, "task.json"), encoding="utf-8") as f:
                rule = json.load(f).get("rule")
        except (OSError, ValueError):
            rule = None
        grade_py = os.path.join(base, task, "grade.py")
        got = {}
        for arm in ("with", "without"):
            runs = tries(results, task, arm)
            follows = [graded(grade_py, r) for r in runs]
            opens = [transcript.ran(os.path.join(r, "transcript.jsonl"), "guides.sh", area) for r in runs]
            cost += sum(transcript.cost(os.path.join(r, "transcript.jsonl")) for r in runs)
            got[arm] = (follows, opens)
        (wf, wo), (nf, no) = got["with"], got["without"]
        if not wf or not nf:
            verdict = "FAIL: a run is missing"
        elif rule == "none":
            if not all(wf + nf):
                verdict = "FAIL: the output is wrong"
            elif any(wo + no):
                verdict = "FAIL: the script ran for a task outside its area"
            else:
                verdict = "PASS"
        elif not all(wf):
            verdict = "FAIL: the rule isn't followed with the reference"
        elif not all(wo):
            verdict = "FAIL: the script didn't run"
        elif all(nf) and len(nf) >= CUT_TRIES and len(wf) >= CUT_TRIES:
            verdict = "CUT: the rule is followed without the reference in every try, so it adds nothing"
            cut.append(rule)
        elif all(nf):
            verdict = f"WAIT: both followed in {len(nf)} of {len(nf)} tries; run {CUT_TRIES} before cutting"
        else:
            verdict = "PASS"
        if not verdict.startswith("PASS"):
            bad += 1
        lines.append(f"{task}: {rule}: with {sum(wf)}/{len(wf)} follow, without {sum(nf)}/{len(nf)} follow, "
                     f"script ran {sum(wo)}/{len(wo)} -> {verdict}")
    return lines, bad, cut, cost


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(2)
    lines, bad, cut, cost = verdicts(*sys.argv[1:4], only=sys.argv[4:])
    print("\n".join(lines))
    if cut:
        print("Cut: " + ", ".join(cut))
    print(f"Cost: ${cost:.4f}")
    print(f"FAILS: {bad}")
    sys.exit(1 if bad else 0)
