#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = []
# ///
"""Check the unit tests of a written skill's check: they run on skill_check, and they pass.

Usage (the first line runs it through uv, which fetches the pinned Python):
    check_tests.py <skill folder>

The tests are run with the packages the check's own header pins, skill_check among them, which fails them when a rule
has no case. Prints a line per broken rule, `<rule> <where>: <what the rule says>. Fix: <its fix>`, both from
rules.json, with what the tests printed under T3's; then, when the tests are there, `FAILS: <n>`, how many failed.
Exits 0 at `FAILS: 0`, else 1. A skill with no check that runs on skill_check has nothing to test; check_sort.py allows
that only of one that starts a workflow.
"""

import argparse
import re
import subprocess  # ruff: ignore[suspicious-subprocess-import]: runs the skill's own tests through uv, never a shell
import sys
from pathlib import Path

from report import fail, report

PYTHON = f"{sys.version_info.major}.{sys.version_info.minor}"
RUNS = re.compile(r"^\s*sys\.exit\(skill_check\.main\(", re.MULTILINE)  # how a skill's own check ends
FAILED = re.compile(r"(?:failures|errors)=(\d+)")  # in the last line unittest prints


def run(script: Path, tests: Path) -> tuple[bool, str]:
    """Run a check's tests with the packages the check pins: whether they passed, and what they printed."""
    command = ["uv", "run", "--quiet", "--no-project", "--python", PYTHON, "--with-requirements", str(script)]
    command += ["python", "-B", "-m", "unittest", "discover", "-s", str(tests.parent), "-p", tests.name]
    # uv and python are fixed, and the tests are the skill's own
    proc = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        command, capture_output=True, text=True, errors="replace", check=False
    )
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def check(out: Path) -> tuple[list[str], int | None]:
    """Hold a written skill's tests to the rules; gives a line for the one that broke, and how many tests failed.

    How many is None when there are no tests to run.
    """
    # a skill may keep an old check script too, which doesn't run on skill_check
    checks = [script for script in (out / "scripts").glob("check_*.py") if RUNS.search(script.read_text("utf-8"))]
    if not checks:
        return [], 0
    tests = out / "tests" / f"test_{checks[0].name}"
    if not tests.is_file():
        return [fail("T1", tests)], None
    if "(testing.CheckTests)" not in tests.read_text(encoding="utf-8"):
        return [fail("T2", tests)], None
    passed, told = run(checks[0], tests)
    if passed:
        return [], 0
    failed = sum(map(int, FAILED.findall(told.splitlines()[-1])))  # 0 when they couldn't be run at all
    return [f"{fail('T3', tests)}\n{told}"], failed or 1


def main(argv: list[str] | None = None) -> int:
    """Check the skill named on the command line and print the lines; 0 when no rule is broken, else 1."""
    parser = argparse.ArgumentParser(description="Check the unit tests of a written skill's check.")
    parser.add_argument("skill", type=Path, help="the skill's folder, in its plugin")
    args = parser.parse_args(argv)
    return report(*check(args.skill.resolve()))


if __name__ == "__main__":
    sys.exit(main())
