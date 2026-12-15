# Copyright 2026 Bold Minds
"""Unit tests for scripts/check_scripts.py: each case's units and rules in a fresh folder, then all main() prints."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

import check_scripts  # ruff: ignore[module-import-not-at-top-of-file]: needs the path set above

RULES = {rule["id"]: rule for rule in json.loads((SKILL / "rules.json").read_text(encoding="utf-8"))}
WHOLE, PRICES = "scripts/check_menu.py:", "scripts/check_menu.py:prices"
UNITS = [{"unit": WHOLE, "from": 1, "to": 40}, {"unit": PRICES, "from": 20, "to": 30}]
TWIN = {"unit": PRICES, "from": 32, "to": 35}  # another function of the same name
MOST = {"unit": WHOLE, "line": 4, "rule": "a menu has at most 14 dishes", "reads": "output"}
PRICED = {"unit": PRICES, "line": 20, "rule": "every dish has a price", "reads": "output"}

# Each case: what old-units.json holds, then old-rules.json, when it is there.
PASSES = {
    "every unit has a rule, on its first line or its last": (UNITS, [MOST, PRICED, PRICED | {"line": 30}]),
    "a unit may hold no rule, with the reason": (UNITS, [{"unit": WHOLE, "line": 1, "none": "only runs it"}, PRICED]),
    "a rule may read the inputs, or the steps": (UNITS, [MOST | {"reads": "inputs"}, PRICED | {"reads": "steps"}]),
    "two functions of one name are each covered": ([*UNITS, TWIN], [MOST, PRICED, PRICED | {"line": 33}]),
    "an old skill with no script has nothing to cover": ([],),
}
# Each case: the same, then the broken rule and where it broke.
BREAKS = {
    "S4: no rule is read yet": ((UNITS[:1],), "S4", f"{WHOLE} line 1"),
    "S4: a unit isn't covered": ((UNITS, [MOST]), "S4", f"{PRICES} line 20"),
    "S4: only one of two functions of one name is covered": (
        ([*UNITS, TWIN], [MOST, PRICED]),
        "S4",
        f"{PRICES} line 32",
    ),
    "S4: a rule doesn't say what it reads": ((UNITS, [MOST, PRICED | {"reads": "menu"}]), "S4", f"{PRICES} line 20"),
    "S4: a rule has no words": ((UNITS, [MOST, PRICED | {"rule": " "}]), "S4", f"{PRICES} line 20"),
    "S4: a none has no reason": (
        (UNITS, [MOST, {"unit": PRICES, "line": 20, "none": ""}]),
        "S4",
        f"{PRICES} line 20",
    ),
    "S5: a rule's line is before its unit": ((UNITS, [MOST, PRICED, PRICED | {"line": 19}]), "S5", f"{PRICES} line 19"),
    "S5: a rule's line is after its unit": ((UNITS, [MOST, PRICED, PRICED | {"line": 31}]), "S5", f"{PRICES} line 31"),
    "S5: a rule names no unit of the old skill": (
        (UNITS, [MOST, PRICED, PRICED | {"unit": "prices"}]),
        "S5",
        "prices line 20",
    ),
}


def run(root: Path, held: tuple[object, ...]) -> tuple[int, str]:
    """Write a case's files and run main() on them; gives the exit code and what it printed."""
    for name, value in zip(("old-units.json", "old-rules.json"), held, strict=False):
        (root / name).write_text(json.dumps(value), encoding="utf-8")
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        code = check_scripts.main([str(root)])
    return code, printed.getvalue()


class TestMain(unittest.TestCase):
    """main() prints a line per broken rule, then the count."""

    def test_main_succeeds(self) -> None:
        """Rules that cover every unit print the zero count."""
        for name, held in PASSES.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)

                # Act
                result = run(root, held)

                # Assert
                self.assertEqual(result, (0, "FAILS: 0\n"))

    def test_main_fails(self) -> None:
        """A broken rule prints its id, where it broke, what it says and its fix, then the count."""
        for name, (held, rule, place) in BREAKS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                line = f"{rule} {place.format(root=root)}: {RULES[rule]['rule']}. Fix: {RULES[rule]['fix']}\n"

                # Act
                result = run(root, held)

                # Assert
                self.assertEqual(result, (1, f"{line}FAILS: 1\n"))

    def test_main_fails_with_rules_it_cant_read(self) -> None:
        """Rules that aren't a list of objects print no count, since what else is broken isn't known."""
        for name, rules in {"an object": {"rules": []}, "a list of words": ["a menu has at most 14 dishes"]}.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                root = Path(folder)
                line = f"S1 {root}/old-rules.json: {RULES['S1']['rule']}. Fix: {RULES['S1']['fix']}\n"

                # Act
                result = run(root, (UNITS, rules))

                # Assert
                self.assertEqual(result, (1, line))


if __name__ == "__main__":
    unittest.main()
