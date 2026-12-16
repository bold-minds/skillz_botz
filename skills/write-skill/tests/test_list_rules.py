# Copyright 2026 Bold Minds
"""Unit tests for scripts/list_rules.py: each case of list_rules_cases.json, then all main() prints and writes.

The `writes` at the top of the JSON are what every listing writes, by its command, unless a case has its own.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tools.tests.case_folder import each, put, run, text, there

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import list_rules

CASES = json.loads(Path(__file__).with_name("list_rules_cases.json").read_text(encoding="utf-8"))


def arrange(root: Path, case: dict[str, Any]) -> dict[str, str]:
    """Write a case's files and links, beside the plugin's own file; gives all the files there are."""
    put(root, {"made/.claude-plugin/plugin.json": {"name": "made"}} | case["files"])
    for name, target in case.get("links", {}).items():
        (root / name).symlink_to(root / target)
    return there(root)


def texts(files: dict[str, Any]) -> dict[str, str]:
    """Give the text each file holds."""
    return {name: text(held) for name, held in files.items()}


class TestMain(unittest.TestCase):
    """main() lists the rows into sentences.json and keeps their rulings, or says what stops it."""

    maxDiff = None

    def test_main_succeeds(self) -> None:
        """Each text becomes a row, the rulings of the rows still listed stand, and the counts are printed."""
        for name, command, case in each(CASES["lists"]):
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                files = arrange(Path(folder), case)

                # Act
                result = run(list_rules.main, Path(folder), command)

                # Assert
                after = files | texts(CASES["writes"][command] | case.get("writes", {}))
                self.assertEqual((result, there(Path(folder))), ((0, case["prints"]), after))

    def test_main_fails(self) -> None:
        """When the listing stops, the line says why, and no row, ruling or copy is written."""
        for name, command, case in each(CASES["stops"]):
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                files = arrange(Path(folder), case)

                # Act
                result = run(list_rules.main, Path(folder), command)

                # Assert
                after = files | texts(case.get("writes", {}))
                self.assertEqual((result, there(Path(folder))), ((1, case["prints"]), after))


if __name__ == "__main__":
    unittest.main()
