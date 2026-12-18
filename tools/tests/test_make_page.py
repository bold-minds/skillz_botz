# Copyright 2026 Bold Minds
"""Unit tests for tools/make_page.py: each case in make_page_cases.json, checking what main() prints and the page.

A case that makes a whole page has its files in a folder of make_page_files/, including made.html, the page it should
make. Any other case has its data in data.json, which is empty unless the case fills it in.
"""

import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from tools import make_page
from tools.tests import case_folder

CASES = json.loads(Path(__file__).with_name("make_page_cases.json").read_text(encoding="utf-8"))
DRAWN = "{% from 'parts.html' import drawing %}\n{{ drawing(svg, 'The field', {'Friday': ['Tent']}, 'Day') }}"


def run(folder: str, command: str) -> tuple[int, str, str]:
    """Run main() in the folder; return the exit code, what it printed, and the page without its styles and script."""
    code, printed = case_folder.run(make_page.main, Path(folder), command)
    made = case_folder.there(Path(folder)).get("out.html", "")
    return code, printed, re.sub(r"<(style|script)>\n.*</\1>\n", "", made, flags=re.DOTALL)


class TestMain(unittest.TestCase):
    """main() writes the page and prints its path, or prints what is wrong and writes nothing."""

    maxDiff = None

    def test_main_succeeds(self) -> None:
        """The page contains what the template and its data say."""
        for name, case in CASES["made"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                case_folder.put(Path(folder), {"data.json": {}} | case["files"])

                # Act
                result = run(folder, f"page.html data.json out.html {case.get('added', '')}")

                # Assert
                self.assertEqual(result, (0, "Page: out.html\n", case["page"]))

    def test_main_succeeds_with_a_whole_page(self) -> None:
        """The base template shows the title twice, then the body, and adds the stamp."""
        for name, case in CASES["whole"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                files = Path(__file__).with_name("make_page_files") / case["folder"]
                shutil.copytree(files, folder, dirs_exist_ok=True)

                # Act
                code, printed, page = run(folder, case["run"])

                # Assert
                made = (files / "made.html").read_text(encoding="utf-8")
                self.assertEqual((code, printed, f"{page}\n"), (0, "Page: out.html\n", made))

    def test_main_fails(self) -> None:
        """One line names the file, and the line number in it when there is one."""
        for name, case in CASES["refused"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                case_folder.put(Path(folder), {"data.json": {}} | case["files"])

                # Act
                result = run(folder, f"page.html data.json out.html {case.get('added', '')}")

                # Assert
                self.assertEqual(result, (1, case["prints"], ""))

    def test_main_fails_with_a_broken_drawing(self) -> None:
        """The message names the drawing by its caption, and gives the template line that shows it."""
        for name, case in CASES["broken drawings"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                case_folder.put(Path(folder), {"data.json": {}, "page.html": DRAWN, "field.svg": case["svg"]})

                # Act
                result = run(folder, "page.html data.json out.html svg=field.svg")

                # Assert
                self.assertEqual(result, (1, case["prints"], ""))


if __name__ == "__main__":
    unittest.main()
