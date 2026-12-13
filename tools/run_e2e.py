#!/usr/bin/env -S uv run --no-project --python 3.14 python
# Copyright 2026 Bold Minds
"""Run a skill end to end on its made-up cases, and say whether each output still meets what its case expects.

Usage:
    run_e2e.py <skill folder> [<case> ...]

Each case is a folder in `<skill>/tests/e2e/`: `inputs/`, the files the skill is given, and `case.json`, the inputs to
pass (`<input>: <path in inputs/>`) and what the output must meet. Every case runs unless some are named.

A run starts from a fresh `.e2e/<skill>/<case>/` at the repo's root, holding a copy of the case's inputs, so the case
itself never changes. call_skill.py runs the skill there and its lines go to `call.log`; the verdict on each expectation
goes to `eval.txt`. The folder stays, to read the output.

Expectations, by `kind`:
- `printed`: call_skill.py printed a line holding `text`.
- `file`: some path matching `glob` exists, or, with `exists` false, none does.
- `text`: a file matching `glob` has a match of `regex`, or, with `found` false, none has.
- `row`: write-skill's rulings: the row whose `field` (default `text`) holds `has` goes to one of `goes_to`.

Prints `PASS` or `FAIL` with the why for each expectation, then `e2e: <case>: <n> of <m> passed` per case. Exits 0 when
every expectation of every case passed, else 1.
"""

import json
import re
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]: runs call_skill.py, never a shell
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RULINGS = json.loads((ROOT / "tools" / "config" / "sort.json").read_text(encoding="utf-8"))["rulings_file"]


def matches(work: Path, glob: str) -> list[Path]:
    """List the files and folders under the run's folder that match a glob.

    Returns:
        The paths.

    """
    return sorted(work.glob(glob))


def met(work: Path, printed: str, expect: dict[str, Any]) -> tuple[bool, str]:
    """Judge one expectation against the run's output.

    Returns:
        Whether it holds, and what was found when it doesn't.

    """
    kind = expect["kind"]
    if kind == "printed":
        return expect["text"] in printed, "not printed"
    if kind == "file":
        found = matches(work, expect["glob"])
        return bool(found) == expect.get("exists", True), f"found {[str(p.relative_to(work)) for p in found]}"
    if kind == "text":
        pattern = re.compile(expect["regex"])
        hits = [
            p for p in matches(work, expect["glob"]) if p.is_file() and pattern.search(p.read_text("utf-8", "replace"))
        ]
        return bool(hits) == expect.get("found", True), f"in {[str(p.relative_to(work)) for p in hits]}"
    if kind == "row":
        files = list(work.rglob(RULINGS))
        rows = json.loads(files[0].read_text(encoding="utf-8")).get("rows", []) if files else []
        field = expect.get("field", "text")
        hits = [row for row in rows if expect["has"] in str(row.get(field, ""))]
        wrong = [
            f"{row.get('id')} goes to {row.get('goes_to')!r}"
            for row in hits
            if row.get("goes_to") not in expect["goes_to"]
        ]
        return bool(hits) and not wrong, "; ".join(wrong) or "no such row"
    return False, f"unknown kind {kind!r}"


def run_case(skill: Path, case: Path) -> tuple[int, int, list[str]]:
    """Run the skill on one case, judge its output, and write call.log and eval.txt.

    Returns:
        How many expectations passed, how many there are, and the lines to print.

    """
    spec = json.loads((case / "case.json").read_text(encoding="utf-8"))
    work = ROOT / ".e2e" / skill.name / case.name
    shutil.rmtree(work, ignore_errors=True)
    shutil.copytree(case / "inputs", work)
    pairs = [f"{name}={path}" for name, path in spec["inputs"].items()]
    # call_skill.py is this repo's own script, given the skill's folder and the case's inputs
    proc = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        [str(ROOT / "tools" / "call_skill.py"), str(skill.resolve()), *pairs],
        capture_output=True,
        text=True,
        errors="replace",
        cwd=work,
        check=False,
    )
    printed = proc.stdout + proc.stderr
    (work / "call.log").write_text(printed, encoding="utf-8")
    verdicts = [] if spec["expect"] else ["FAIL the case expects something: case.json's expect is empty"]
    for expect in spec["expect"]:
        ok, found = met(work, printed, expect)
        why = expect.get("why") or expect.get("kind")
        verdicts.append(f"PASS {why}" if ok else f"FAIL {why}: {found}")
    passed = sum(line.startswith("PASS") for line in verdicts)
    summary = f"e2e: {case.name}: {passed} of {len(verdicts)} passed"
    (work / "eval.txt").write_text("\n".join([*verdicts, summary]) + "\n", encoding="utf-8")
    return passed, len(verdicts), [*verdicts, summary]


def main(argv: list[str] | None = None) -> int:
    """Run the named cases, or all of them.

    Returns:
        0 when every expectation passed, else 1.

    """
    args = sys.argv[1:] if argv is None else argv
    if not args:
        sys.stdout.write("usage: run_e2e.py <skill folder> [<case> ...]\n")
        return 1
    skill = Path(args[0])
    cases_dir = skill / "tests" / "e2e"
    cases = [cases_dir / name for name in args[1:]] or sorted(p.parent for p in cases_dir.glob("*/case.json"))
    if not cases:
        sys.stdout.write(f"e2e: {skill} has no cases in {cases_dir}\n")
        return 1
    # the cases share nothing, so they run side by side
    with ThreadPoolExecutor(max_workers=len(cases)) as pool:
        results = list(pool.map(lambda case: run_case(skill, case), cases))
    sys.stdout.write("".join(f"{line}\n" for _, _, lines in results for line in lines))
    return 0 if all(passed == total for passed, total, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
