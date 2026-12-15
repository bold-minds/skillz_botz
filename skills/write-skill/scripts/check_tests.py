#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["markdown-it-py==4.3.0", "pyyaml==6.0.3"]
# ///
"""Check the unit tests of a written skill's check: they run on skill_check, and they pass.

Usage (the first line runs it through uv, which fetches the pinned Python and packages):
    check_tests.py <skill folder>

The tests are run with the packages the check's own header pins, skill_check among them, which fails them when a rule
has no case. Prints a line per broken rule, `<rule> <where>: <what the rule says>. Fix: <its fix>`, both from
rules.json, with what the tests printed under T3's; then, when there are tests to run, `FAILS: <n>`, how many failed.
Exits 0 at `FAILS: 0`, else 1. A skill that only starts a workflow has no check of its own, so nothing to test.
"""

import argparse
import re
import subprocess  # ruff: ignore[suspicious-subprocess-import]: runs the skill's own tests through uv, never a shell
import sys
from pathlib import Path

from check_sort import fail, report, split, starts

PYTHON = f"{sys.version_info.major}.{sys.version_info.minor}"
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


def check(out: Path) -> tuple[list[str], int]:
    """Hold a written skill's tests to the rules; gives a line for the one that broke, and how many tests failed."""
    skill_md = (out / "SKILL.md").read_text(encoding="utf-8")
    if starts(out, split(skill_md)[0]):
        return [], 0
    # the one the hook runs, since a skill may keep an old check script too
    script = next(script for script in (out / "scripts").glob("check_*.py") if f"/{script.name} --hook" in skill_md)
    tests = out / "tests" / f"test_{script.name}"
    if not tests.is_file():
        return [fail("T1", tests)], 0
    if "(testing.CheckTests)" not in tests.read_text(encoding="utf-8"):
        return [fail("T2", tests)], 0
    passed, told = run(script, tests)
    failed = sum(map(int, FAILED.findall(told.splitlines()[-1])))
    return ([], 0) if passed else ([f"{fail('T3', tests)}\n{told}"], failed)


def main(argv: list[str] | None = None) -> int:
    """Check the skill named on the command line and print the lines; 0 when no rule is broken, else 1."""
    parser = argparse.ArgumentParser(description="Check the unit tests of a written skill's check.")
    parser.add_argument("skill", type=Path, help="the skill's folder, in its plugin")
    args = parser.parse_args(argv)
    fails, count = check(args.skill.resolve())
    return report(fails, count=count)


if __name__ == "__main__":
    sys.exit(main())
