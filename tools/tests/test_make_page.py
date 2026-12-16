# Copyright 2026 Bold Minds
"""Unit tests for tools/make_page.py: each case of make_page_cases.json, then what main() prints and the page.

A case whose page is a whole one has its files in a folder of make_page_files/, the page it makes, made.html, too.
"""

import contextlib
import io
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tools import make_page

CASES = json.loads(Path(__file__).with_name("make_page_cases.json").read_text(encoding="utf-8"))
DRAWN = "{% from 'parts.html' import drawing %}\n{{ drawing(svg, 'The field', {'Friday': ['Tent']}, 'Day') }}"


def put(folder: str, files: dict[str, Any]) -> None:
    """Write each file, a text as it is and anything else as JSON, beside a data.json that holds nothing."""
    for name, held in ({"data.json": {}} | files).items():
        text = held if isinstance(held, str) else json.dumps(held)
        Path(folder, name).write_text(text, encoding="utf-8", errors="surrogateescape")  # "\udcff" is the byte ff


def run(folder: str, args: list[str]) -> tuple[int, str, str]:
    """Run main() in the folder; gives the exit code, what it printed, and the page, less its styles and script."""
    printed = io.StringIO()
    with contextlib.chdir(folder), contextlib.redirect_stdout(printed):
        code = make_page.main(args)
    made = "".join(out.read_text(encoding="utf-8") for out in Path(folder).glob("out.html"))
    return code, printed.getvalue(), re.sub(r"<(style|script)>\n.*</\1>\n", "", made, flags=re.DOTALL)


class TestMain(unittest.TestCase):
    """main() writes the page and prints its path, or prints what is wrong and writes none."""

    maxDiff = None

    def test_main_succeeds(self) -> None:
        """The page holds what the template and its data say."""
        for name, case in CASES["made"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                put(folder, case["files"])

                # Act
                result = run(folder, ["page.html", "data.json", "out.html", *case.get("added", [])])

                # Assert
                self.assertEqual(result, (0, "Page: out.html\n", case["page"]))

    def test_main_succeeds_with_a_whole_page(self) -> None:
        """The base shows the title twice, then the body, and is stamped."""
        for name, case in CASES["whole"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                files = Path(__file__).with_name("make_page_files") / case["folder"]
                shutil.copytree(files, folder, dirs_exist_ok=True)

                # Act
                code, printed, page = run(folder, case["run"].split())

                # Assert
                made = (files / "made.html").read_text(encoding="utf-8")
                self.assertEqual((code, printed, f"{page}\n"), (0, "Page: out.html\n", made))

    def test_main_fails(self) -> None:
        """One line names the file, and the line in it where there is one."""
        for name, case in CASES["refused"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                put(folder, case["files"])

                # Act
                result = run(folder, ["page.html", "data.json", "out.html", *case.get("added", [])])

                # Assert
                self.assertEqual(result, (1, case["prints"], ""))

    def test_main_fails_with_a_broken_drawing(self) -> None:
        """The line names the drawing by its caption, and the template's line that shows it."""
        for name, case in CASES["broken drawings"].items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                put(folder, {"page.html": DRAWN, "field.svg": case["svg"]})

                # Act
                result = run(folder, ["page.html", "data.json", "out.html", "svg=field.svg"])

                # Assert
                self.assertEqual(result, (1, case["prints"], ""))


if __name__ == "__main__":
    unittest.main()
