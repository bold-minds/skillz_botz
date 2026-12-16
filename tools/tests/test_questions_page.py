# Copyright 2026 Bold Minds
"""Tests of the script in tools/page/questions.html: each case of questions_page_cases.json, in Chrome.

A case is its steps, then what the first tab has. Each step is the name of a function below and what it takes; it is
done in the first tab, unless it ends in `tab 2`, another of the same browser.
"""

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any, ClassVar

from playwright.sync_api import Browser, Page, Playwright, sync_playwright

from tools import make_page
from tools.tests import case_folder

CASES = json.loads(Path(__file__).with_name("questions_page_cases.json").read_text(encoding="utf-8"))
FILES = Path(__file__).with_name("questions_page_files")
STORE, LOOK = ((FILES / name).read_text(encoding="utf-8") for name in ("store.js", "look.js"))
# where Chrome is told the page is, as it is on a site: a file:// page that is opened again on a busy machine sometimes
# finds its localStorage empty, whatever page it is
ADDRESS = "https://page.test/"

type Tabs = dict[str, Page]


def press(tabs: Tabs, card: str, button: str, tab: str = "tab 1") -> None:
    """Press a card's button, at once: a click with the mouse can take a second in a tab that isn't in front."""
    tabs[tab].dispatch_event(f"#{card} .{button}", "click")


def note(tabs: Tabs, card: str, words: str, tab: str = "tab 1") -> None:
    """Write a card's notes."""
    tabs[tab].fill(f"#{card} .notes", words)


def wait(tabs: Tabs, milliseconds: int, tab: str = "tab 1") -> None:
    """Let time pass, on the tab's own clock: in three seconds the store is read, and has what was given."""
    tabs[tab].clock.run_for(milliseconds)


def reload(tabs: Tabs) -> None:
    """Open the page again."""
    tabs["tab 1"].reload()


def store(tabs: Tabs, state: str) -> None:
    """Take the store down, or bring it back up."""
    tabs["tab 1"].evaluate("(state) => localStorage.setItem('store', state)", state)


STEPS = {"press": press, "note": note, "wait": wait, "reload": reload, "store": store}


class TestQuestionsPage(unittest.TestCase):
    """What the owner gives is saved, or kept in the browser, and shown when the page is opened again."""

    playwright: ClassVar[Playwright]
    chrome: ClassVar[Browser]
    page: ClassVar[str]

    @classmethod
    def setUpClass(cls) -> None:
        """Make the page and start Chrome, with no window."""
        folder = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        case_folder.put(folder, {"open.json": CASES["data"]})
        case_folder.run(make_page.main, folder, "questions.html open.json page.html")
        cls.page = (folder / "page.html").read_text(encoding="utf-8")
        cls.playwright = cls.enterClassContext(sync_playwright())
        cls.chrome = cls.enterClassContext(cls.playwright.chromium.launch(channel="chrome"))

    def look(self, script: str, steps: list[list[Any]]) -> dict[str, object]:
        """Open the page in two tabs of a fresh browser that runs the script first, take the steps, and look."""
        with self.chrome.new_context() as browser:
            browser.add_init_script(script)
            browser.route(ADDRESS, lambda route: route.fulfill(body=self.page, content_type="text/html"))
            browser.clock.install()
            tabs = {"tab 1": browser.new_page(), "tab 2": browser.new_page()}
            for tab in tabs.values():
                tab.goto(ADDRESS)
            for name, *takes in steps:
                STEPS[name](tabs, *takes)
            return tabs["tab 1"].evaluate(LOOK)

    def test_questions_page_succeeds(self) -> None:
        """With the store, it has what was given; the browser keeps only what it hasn't."""
        for name, case in CASES["with the store"].items():
            with self.subTest(name):
                # Act
                result = self.look(STORE, case["steps"])

                # Assert
                self.assertEqual(result, case["has"])

    def test_questions_page_succeeds_with_no_store(self) -> None:
        """The browser keeps it all, and the page says so."""
        for name, case in CASES["with no store"].items():
            with self.subTest(name):
                # Act
                result = self.look("", case["steps"])

                # Assert
                self.assertEqual(result, case["has"])

    def test_questions_page_fails_with_the_store_down(self) -> None:
        """The store stays as it was, the browser keeps what was given since, and the page says so."""
        for name, case in CASES["with the store down"].items():
            with self.subTest(name):
                # Act
                result = self.look(STORE, case["steps"])

                # Assert
                self.assertEqual(result, case["has"])


if __name__ == "__main__":
    unittest.main()
