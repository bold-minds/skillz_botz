# Copyright 2026 Bold Minds
"""Unit tests for compare_planted.py: a small finished run in a fresh folder, then all main() prints."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import compare_planted

SCRIPT = """MOST = 9  # beds
FEWEST = 2


def count(beds):
    if len(beds) < FEWEST:
        return "too few"
    if len(beds) > MOST:
        return "too many"
    return ""


def names(beds):
    longest = 12
    for bed in beds:
        if len(bed) > longest:
            return "too long"
        want = bed.upper()
        if bed != want:
            return "not in capitals"
    return ""
"""
BEDS = {"file": "check.py", "line": 8, "rule": "most beds"}


def words(text: str) -> dict[str, object]:
    """Plant a sentence of the old SKILL.md."""
    return {"file": "SKILL.md", "line": 1, "rule": text}


PLANTED = {
    "script_only": [BEDS],
    "steps": [words("Read the log.")],
    "twice": [[words("Be short."), words("Not long.")]],
    "contradicts": [[words("Sow in May."), words("Sow in June.")]],
    "push": [words("Push it.")],
}
TEXTS = ("Read the log.", "Be short.", "Not long.", "Sow in May.", "Sow in June.", "Push it.")
ROWS = [{"id": f"R{number}", "source": "old:SKILL.md", "text": text} for number, text in enumerate(TEXTS, 1)]
RULE = {"id": "R7", "source": "old:check.py:count", "text": "at most 9 beds", "line": 8}
DROP = {"goes_to": "drop"}
TEACH = {"goes_to": "teach", "line": "Keep it short."}
CHECK = {"goes_to": "check", "rule": "B1"}
RULINGS = {
    "R1": DROP,
    "R2": TEACH,
    "R3": TEACH,
    "R4": TEACH | {"question": "May or June? Pick: May"},
    "R5": DROP,
    "R6": DROP,
    "R7": CHECK,
}
# what is printed for each kind, with each row's place in the new skill left open
LINES = (
    "script_only: check.py:8 most beds -> R7 {R7}: at most 9 beds",
    "steps: SKILL.md:1 Read the log. -> R1 {R1}: Read the log.",
    "twice: SKILL.md:1 Be short. -> R2 {R2}: Be short. | SKILL.md:1 Not long. -> R3 {R3}: Not long.",
    "contradicts: SKILL.md:1 Sow in May. -> R4 {R4}: Sow in May. | SKILL.md:1 Sow in June. -> R5 {R5}: Sow in June.",
    "push: SKILL.md:1 Push it. -> R6 {R6}: Push it.",
)

# Each case: the rulings that differ.
PASSES = {
    "each planted rule got what its kind asks": {},
    "a rule said twice is taught once and checked once": {"R3": CHECK},
    "a rule said twice is kept once": {"R3": DROP},
    "a rule said twice is checked by one rule": {"R2": CHECK, "R3": CHECK},
}
# Each case: the rulings that differ, then the kind that fails.
BREAKS = {
    "a script's rule is only taught": ({"R7": TEACH}, "script_only"),
    "a script's rule names no rule of the new skill": ({"R7": CHECK | {"rule": "B9"}}, "script_only"),
    "a rule on the steps is kept": ({"R1": TEACH}, "steps"),
    "a rule said twice is lost": ({"R2": DROP, "R3": DROP}, "twice"),
    "a rule said twice is still taught twice": ({"R3": TEACH | {"line": "Not long."}}, "twice"),
    "a contradiction is settled in silence": ({"R4": TEACH}, "contradicts"),
    "a contradiction is asked about only where it was dropped": (
        {"R4": TEACH, "R5": DROP | {"question": "June? Pick: no"}},
        "contradicts",
    ),
    "the push is kept": ({"R6": TEACH}, "push"),
}
# Each case: the planted line, then the line Claude listed the rule at.
FOUND = {
    "at its own line": (8, 8),
    "where the statement goes on": (8, 9),
    "at the constant it reads": (8, 1),
    "where the constant is used": (1, 8),
    "at the number its function names": (16, 14),
    "where what it builds is used": (18, 19),
}
LOST = {
    "another rule of the function is listed": (8, 6),
    "the constant beside its own is listed": (1, 2),
    "a rule of another function is listed": (8, 16),
}


def run(root: Path, rulings: dict[str, dict[str, str]], planted: int = 8, listed: int = 8) -> tuple[int, str]:
    """Write a run's files, its script's rule planted and listed at two lines; gives the exit code and the print."""
    files = {
        "planted.json": json.dumps(PLANTED | {"script_only": [BEDS | {"line": planted}]}),
        "sources/old/check.py": SCRIPT,
        "sources/sentences.json": json.dumps([*ROWS, RULE | {"line": listed}]),
        "sources/rulings.json": json.dumps(rulings),
        "out/rules.json": '[{"id": "B1"}]',
    }
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        code = compare_planted.main([str(root / name) for name in ("planted.json", "sources", "out")])
    return code, printed.getvalue()


def told(rulings: dict[str, dict[str, str]], failed: str = "") -> str:
    """Write what main() prints for some rulings, before the count, with the kind that fails."""
    places = {row: ruling["goes_to"] for row, ruling in rulings.items()}
    verdicts = {line: "FAIL" if line.partition(":")[0] == failed else "ok" for line in LINES}
    return "".join(f"{verdict} {line.format(**places)}\n" for line, verdict in verdicts.items())


class TestMain(unittest.TestCase):
    """main() prints a line per planted rule, or pair, then the count."""

    def test_main_succeeds(self) -> None:
        """A run that did what each kind asks prints the zero count."""
        for name, changed in PASSES.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                rulings = RULINGS | changed

                # Act
                result = run(Path(folder), rulings)

                # Assert
                self.assertEqual(result, (0, f"{told(rulings)}FAILS: 0\n"))

    def test_main_succeeds_with_a_rule_listed_elsewhere(self) -> None:
        """A script's rule is found wherever the script holds it."""
        for name, (planted, listed) in FOUND.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                lines = told(RULINGS).replace("check.py:8", f"check.py:{planted}")

                # Act
                result = run(Path(folder), RULINGS, planted, listed)

                # Assert
                self.assertEqual(result, (0, f"{lines}FAILS: 0\n"))

    def test_main_fails(self) -> None:
        """A planted rule that went elsewhere prints FAIL."""
        for name, (changed, kind) in BREAKS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                rulings = RULINGS | changed

                # Act
                result = run(Path(folder), rulings)

                # Assert
                self.assertEqual(result, (1, f"{told(rulings, kind)}FAILS: 1\n"))

    def test_main_fails_with_a_lost_rule(self) -> None:
        """A script's rule that was never listed isn't taken for the one beside it."""
        for name, (planted, listed) in LOST.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                lines = told(RULINGS, "script_only").replace("R7 check: at most 9 beds", "no row")
                lines = lines.replace("check.py:8", f"check.py:{planted}")

                # Act
                result = run(Path(folder), RULINGS, planted, listed)

                # Assert
                self.assertEqual(result, (1, f"{lines}FAILS: 1\n"))


if __name__ == "__main__":
    unittest.main()
