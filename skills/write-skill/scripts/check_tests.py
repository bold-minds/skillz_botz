#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = []
# ///
"""Check that a written skill's check has unit tests, and that they pass.

Usage (the first line runs it through uv, which fetches the pinned Python):
    check_tests.py <skill folder>

skill_check runs the tests with the packages pinned in the check's own header, skill_check among them, and fails them
when a rule has no case. Prints a line for each broken rule, `<rule> <where>: <what the rule says>. Fix: <its fix>`,
with the wording and the fix taken from rules.json, and puts what the tests printed under the T2 line. Then, when the
tests exist, prints `FAILS: <n>`, the number of tests that failed. Exits 0 when it prints `FAILS: 0`, and 1 otherwise.
A skill with no check built on skill_check has nothing to test, and check_sort.py allows that only for a skill that
starts a workflow.
"""

import argparse
import re
import subprocess  # ruff: ignore[suspicious-subprocess-import]: runs the skill's own tests through uv, never a shell
import sys
from pathlib import Path

from report import ENDS, fail, report

PYTHON = f"{sys.version_info.major}.{sys.version_info.minor}"
FAILED = re.compile(r"(?:failures|errors)=(\d+)")  # in the last line unittest prints


def run(script: Path) -> tuple[bool, str]:
    """Run a check's tests with the packages the check pins; return whether they passed and what they printed."""
    command = ["uv", "run", "--quiet", "--no-project", "--python", PYTHON, "--with-requirements", str(script)]
    command += ["python", "-B", "-m", "skill_check.testing", str(script)]
    # uv and python are fixed, and the tests are the skill's own
    proc = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        command, capture_output=True, text=True, errors="replace", check=False
    )
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def check(out: Path) -> tuple[list[str], int | None]:
    """Check a written skill's tests; return a line for the rule that broke, and how many tests failed.

    The count is None when there are no tests to run.
    """
    checks = [script for script in (out / "scripts").glob("check_*.py") if ENDS.search(script.read_text("utf-8"))]
    if not checks:
        return [], 0
    tests = out / "tests" / f"{checks[0].stem}.json"
    if not tests.is_file():
        return [fail("T1", tests)], None
    passed, told = run(checks[0])
    if passed:
        return [], 0
    failed = sum(map(int, FAILED.findall(told.splitlines()[-1])))  # 0 when they couldn't be run at all
    return [f"{fail('T2', tests)}\n{told}"], failed or 1


def main(argv: list[str] | None = None) -> int:
    """Check the skill given on the command line and print the result; return 0 when no rule is broken, else 1."""
    parser = argparse.ArgumentParser(description="Check the unit tests of a written skill's check.")
    parser.add_argument("skill", type=Path, help="the skill's folder inside its plugin")
    args = parser.parse_args(argv)
    return report(*check(args.skill.resolve()))


if __name__ == "__main__":
    sys.exit(main())
