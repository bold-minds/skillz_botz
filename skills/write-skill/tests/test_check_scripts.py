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
UNITS = [{"unit": WHOLE, "from": 1, "to": 40, "doc": ""}, {"unit": PRICES, "from": 20, "to": 30, "doc": ""}]
MOST = {"unit": WHOLE, "line": 4, "rule": "a menu has at most 14 dishes", "reads": "output"}
PRICED = {"unit": PRICES, "line": 20, "rule": "every dish has a price", "reads": "output"}

# Each case: what old-units.json holds, then old-rules.json, when it is there.
PASSES = {
    "every unit has a rule, on its first line or its last": (UNITS, [MOST, PRICED, PRICED | {"line": 30}]),
    "a unit may hold no rule, with the reason": (UNITS, [{"unit": WHOLE, "none": "only runs it"}, PRICED]),
    "a rule may read the inputs, or the steps": (UNITS, [MOST | {"reads": "inputs"}, PRICED | {"reads": "steps"}]),
    "two functions may have one name": ([*UNITS, UNITS[1] | {"from": 32, "to": 35}], [MOST, PRICED | {"line": 33}]),
    "an old skill with no script has nothing to cover": ([],),
}
# Each case: the same, then the broken rule and where it broke.
BREAKS = {
    "S4: no rule is read yet": ((UNITS[:1],), "S4", WHOLE),
    "S4: a unit isn't covered": ((UNITS, [MOST]), "S4", PRICES),
    "S4: a rule doesn't say what it reads": ((UNITS, [MOST, PRICED | {"reads": "menu"}]), "S4", PRICES),
    "S4: a rule has no words": ((UNITS, [MOST, PRICED | {"rule": " "}]), "S4", PRICES),
    "S4: a none has no reason": ((UNITS, [MOST, {"unit": PRICES, "none": ""}]), "S4", PRICES),
    "S4: the rules aren't a list": ((UNITS, {"rules": []}), "S4", "{root}/old-rules.json isn't a JSON list of rules"),
    "S5: a rule's line is before its unit": ((UNITS, [MOST, PRICED | {"line": 19}]), "S5", f"{PRICES} line 19"),
    "S5: a rule's line is after its unit": ((UNITS, [MOST, PRICED | {"line": 31}]), "S5", f"{PRICES} line 31"),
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


if __name__ == "__main__":
    unittest.main()
