#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["markdown-it-py==4.3.0", "pyyaml==6.0.3"]
# ///
"""Check the unit tests of a written skill's check: they start from blank_tests.py, and they pass.

Usage (the first line runs it through uv, which fetches the pinned Python and packages):
    check_tests.py <skill folder>

The tests are run with the packages the check's own header pins; blank_tests.py's shared part fails them when a rule
has no case. Prints a line per broken rule, `<rule> <where>: <what the rule says>. Fix: <its fix>`, both from
rules.json, with what the tests printed under T3's; then `FAILS: <n>`. Exits 0 at `FAILS: 0`, else 1. A skill that only
starts a workflow has no check of its own, so nothing to test.
"""

import argparse
import subprocess  # ruff: ignore[suspicious-subprocess-import]: runs the skill's own tests through uv, never a shell
import sys
from pathlib import Path

from check_sort import fail, split, starts

# what every skill's tests share, from blank_tests.py's marker down
MARKER = "# ---- The same in every skill's tests. ----"
SHARED = "".join((Path(__file__).with_name("blank_tests.py")).read_text(encoding="utf-8").partition(MARKER)[1:])
PYTHON = f"{sys.version_info.major}.{sys.version_info.minor}"


def run(script: Path, tests: Path) -> tuple[bool, str]:
    """Run a check's tests with the packages the check pins: whether they passed, and what they printed."""
    command = ["uv", "run", "--quiet", "--no-project", "--python", PYTHON, "--with-requirements", str(script)]
    # uv and python are fixed, and the tests are the skill's own
    proc = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        [*command, "python", "-B", str(tests)], capture_output=True, text=True, errors="replace", check=False
    )
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def check(out: Path) -> list[str]:
    """Hold a written skill's tests to the rules; gives a line per broken one."""
    fields, _ = split((out / "SKILL.md").read_text(encoding="utf-8"))
    if starts(out, fields):
        return []
    script = next((out / "scripts").glob("check_*.py"))
    tests = out / "tests" / f"test_{script.name}"
    if not tests.is_file():
        return [fail("T1", tests)]
    passed, told = run(script, tests)
    shared = tests.read_text(encoding="utf-8").endswith(SHARED)
    return ([] if shared else [fail("T2", tests)]) + ([] if passed else [f"{fail('T3', tests)}\n{told}"])


def main(argv: list[str] | None = None) -> int:
    """Check the skill named on the command line and print the lines; 0 when no rule is broken, else 1."""
    parser = argparse.ArgumentParser(description="Check the unit tests of a written skill's check.")
    parser.add_argument("skill", type=Path, help="the skill's folder, in its plugin")
    args = parser.parse_args(argv)
    fails = check(args.skill.resolve())
    sys.stdout.write("".join(f"{line}\n" for line in fails) + f"FAILS: {len(fails)}\n")
    return int(bool(fails))


if __name__ == "__main__":
    sys.exit(main())
