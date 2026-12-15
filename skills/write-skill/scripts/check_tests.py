#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = []
# ///
"""Check the unit tests of a written skill's check: they prove every rule, and they pass.

Usage (the first line runs it through uv, which fetches the pinned Python):
    check_tests.py <skill folder>

The tests are run with the packages the check's own header pins. Prints a line per broken rule, `<rule> <where>: <what
the rule says>. Fix: <its fix>`, both from rules.json, with what the tests printed under T3's; then `FAILS: <n>`.
Exits 0 at `FAILS: 0`, else 1. A skill with no check, which only starts a workflow, has nothing to test.
"""

import argparse
import ast
import json
import subprocess  # ruff: ignore[suspicious-subprocess-import]: runs the skill's own tests through uv, never a shell
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RULES = {rule["id"]: rule for rule in json.loads((HERE.parent / "rules.json").read_text(encoding="utf-8"))}
# what every skill's tests share, from blank_tests.py's marker down, and the line its passing cases take the place of
BLANK = (HERE / "blank_tests.py").read_text(encoding="utf-8")
SHARED = "".join(BLANK.partition("# ---- The same in every skill's tests. ----")[1:])
UNFILLED = next(line for line in BLANK.splitlines() if line.startswith("SUCCEEDS"))
PYTHON = f"{sys.version_info.major}.{sys.version_info.minor}"


def fail(rule: str, where: object) -> str:
    """Write a broken rule's line: its id, where it broke, what it says and its fix."""
    return f"{rule} {where}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}"


def expected(code: str) -> set[object]:
    """Give every value written in the `FAILS` table, the ids of the rules its cases break among them."""
    tables = [
        node
        for node in ast.parse(code).body
        if isinstance(node, ast.Assign | ast.AnnAssign)
        and "FAILS" in [getattr(name, "id", "") for name in getattr(node, "targets", [getattr(node, "target", None)])]
    ]
    return {node.value for table in tables for node in ast.walk(table) if isinstance(node, ast.Constant)}


def run(script: Path, tests: Path) -> tuple[bool, str]:
    """Run a skill's tests with the packages its check pins: whether they passed, and what they printed."""
    command = ["uv", "run", "--quiet", "--no-project", "--python", PYTHON, "--with-requirements", str(script)]
    # uv and python are fixed, and the folder is the skill's own
    proc = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        [*command, "python", "-B", "-m", "unittest", "discover", "-s", str(tests)],
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def check(out: Path) -> list[str]:
    """Hold a written skill's tests to the rules; gives a line per broken one."""
    script = next((out / "scripts").glob("check_*.py"), None)
    if script is None:
        return []
    tests = out / "tests" / f"test_{script.name}"
    if not tests.is_file():
        return [fail("T1", tests)]
    passed, told = run(script, tests.parent)
    if not passed:
        return [f"{fail('T3', tests)}\n{told}"]
    code = tests.read_text(encoding="utf-8")
    found = expected(code)
    rules = json.loads((out / "rules.json").read_text(encoding="utf-8"))
    unproven = [fail("T2", rule["id"]) for rule in rules if rule["id"] not in found]
    return unproven + ([] if code.endswith(SHARED) and UNFILLED not in code else [fail("T4", tests)])


def main(argv: list[str] | None = None) -> int:
    """Check the skill named on the command line and print the lines; 0 when no rule is broken, else 1."""
    parser = argparse.ArgumentParser(description="Check the unit tests of a written skill's check.")
    parser.add_argument("skill", type=Path, help="the skill's folder")
    args = parser.parse_args(argv)
    fails = check(args.skill.resolve())
    sys.stdout.write("".join(f"{line}\n" for line in fails) + f"FAILS: {len(fails)}\n")
    return int(bool(fails))


if __name__ == "__main__":
    sys.exit(main())
