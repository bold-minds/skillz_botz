# Copyright 2026 Bold Minds
"""Tests of the script in tools/page/questions.html: each case's steps in Chrome, then what is saved, kept and shown."""

import contextlib
import io
import json
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import ClassVar

from playwright.sync_api import Browser, Page, Playwright, sync_playwright

from tools import make_page

ASKED = {
    "title": "Fair",
    "questions": [
        {"id": "Q1", "question": "Cake?", "pick": "No", "why": "Rules"},
        {"id": "Q2", "question": "A band?", "pick": "Yes", "why": "Asked for"},
    ],
}
SAVED = "Saved. Claude reads your answers from here."
UNSAVED = "Kept in this browser only: not saved for Claude."

# claude.ai's db, as its guide describes it: update merges and needs the document, set replaces it, and each takes
# time; two writes at once, which it asks a page not to make, show beside what the browser keeps
STORE = """
const all = () => JSON.parse(localStorage.getItem("db") ?? "{}");
const keep = (path, held) => localStorage.setItem("db", JSON.stringify({...all(), [path]: held}));
const merge = (held, given) =>
  Object.fromEntries(Object.keys({...held, ...given}).map((id) => [id, {...held[id], ...given[id]}]));
const refuse = (when, code) => { if (when) throw Object.assign(new Error(code), {code}); };
const moment = () => new Promise((done) => setTimeout(done, 500));
let writing = false;
window.claude = {use: async () => ({doc: (path) => ({
  get: async () => {
    const held = all()[path];
    await moment();
    return {exists: Boolean(held), data: () => held};
  },
  update: async (given) => {
    refuse(localStorage.getItem("down"), "unavailable");
    refuse(!all()[path], "invalid_argument");
    if (writing) localStorage.setItem("answers/stamp/two writes at once", "true");
    writing = true;
    await moment();
    writing = false;
    keep(path, merge(all()[path], given));
  },
  set: async (given) => keep(path, given),
})})};
"""
LOOK = """() => {
  const kept = Object.entries(localStorage).filter(([key]) => key.startsWith("answers/"));
  const card = (each) => [...each.querySelectorAll("[aria-pressed=true]")].map((button) => button.textContent)
    .concat(each.querySelector(".notes").value).join(" ");
  return {
    store: Object.values(JSON.parse(localStorage.getItem("db") ?? "{}"))[0] ?? null,
    browser: Object.fromEntries(kept.map(([key, value]) => [key.split("/")[2], JSON.parse(value)])),
    cards: [...document.querySelectorAll(".card")].map(card),
    count: document.getElementById("count").textContent,
    saved: document.getElementById("saved").textContent,
  };
}"""

type Step = Callable[[list[Page]], object]


def press(card: str, button: str, tab: int = 0) -> Step:
    """Press a card's button, at once: a click with the mouse can take a second in a tab that isn't in front."""
    return lambda tabs: tabs[tab].dispatch_event(f"#{card} .{button}", "click")


def note(card: str, words: str, tab: int = 0) -> Step:
    """Write a card's notes."""
    return lambda tabs: tabs[tab].fill(f"#{card} .notes", words)


def wait(tab: int = 0, milliseconds: int = 3000) -> Step:
    """Let time pass: in three seconds the store is read, and has what was given."""
    return lambda tabs: tabs[tab].clock.run_for(milliseconds)


def reload(tabs: list[Page]) -> None:
    """Open the page again."""
    tabs[0].reload()


def store(*, down: bool) -> Step:
    """Take the store down, or bring it back."""
    return lambda tabs: tabs[0].evaluate("(down) => localStorage.setItem('down', down)", "yes" if down else "")


# Each case: the steps, in two tabs of one browser, then what the first tab has.
NO_STORE: dict[str, tuple[list[Step], dict[str, object]]] = {
    "nothing given": ([], {"browser": {}, "cards": ["", ""], "count": "0 of 2 answered"}),
    "agreed and disagreed, with notes": (
        [press("Q1", "agree"), press("Q2", "disagree"), note("Q2", "Too loud"), reload],
        {
            "browser": {"Q1": {"agree": True}, "Q2": {"agree": False, "notes": "Too loud"}},
            "cards": ["Agree ", "Disagree Too loud"],
            "count": "2 of 2 answered",
        },
    ),
    "changed to the other": (
        [press("Q1", "agree"), press("Q1", "disagree"), reload],
        {"browser": {"Q1": {"agree": False}}, "cards": ["Disagree ", ""], "count": "1 of 2 answered"},
    ),
    "pressed again, so taken back": (
        [press("Q1", "agree"), press("Q1", "agree"), reload],
        {"browser": {"Q1": {"agree": None}}, "cards": ["", ""], "count": "0 of 2 answered"},
    ),
    "a question answered in each of two tabs": (
        [press("Q1", "agree"), press("Q2", "agree", tab=1), reload],
        {
            "browser": {"Q1": {"agree": True}, "Q2": {"agree": True}},
            "cards": ["Agree ", "Agree "],
            "count": "2 of 2 answered",
        },
    ),
    "one question, answered in one tab and noted in another": (
        [press("Q1", "agree"), note("Q1", "Yes!", tab=1), reload],
        {"browser": {"Q1": {"agree": True, "notes": "Yes!"}}, "cards": ["Agree Yes!", ""], "count": "1 of 2 answered"},
    ),
}
WITH_STORE: dict[str, tuple[list[Step], dict[str, object]]] = {
    "the first answer, then notes": (
        [wait(), press("Q1", "agree"), wait(), note("Q1", "Yes!"), wait()],
        {
            "store": {"Q1": {"agree": True, "notes": "Yes!"}},
            "browser": {},
            "cards": ["Agree Yes!", ""],
            "count": "1 of 2 answered",
            "saved": SAVED,
        },
    ),
    "notes written before the store is read leave the answer there": (
        [wait(), press("Q1", "agree"), wait(), reload, note("Q1", "Yes!"), wait()],
        {
            "store": {"Q1": {"agree": True, "notes": "Yes!"}},
            "browser": {},
            "cards": ["Agree Yes!", ""],
            "count": "1 of 2 answered",
            "saved": SAVED,
        },
    ),
    "an answer changed before the store is read": (
        [wait(), press("Q1", "agree"), wait(), reload, press("Q1", "disagree"), wait()],
        {
            "store": {"Q1": {"agree": False}},
            "browser": {},
            "cards": ["Disagree ", ""],
            "count": "1 of 2 answered",
            "saved": SAVED,
        },
    ),
    "an answer changed while the one before it is written": (
        [
            wait(),
            note("Q2", "Bras"),
            wait(),
            press("Q1", "agree"),
            wait(milliseconds=300),
            note("Q2", "Brass"),
            wait(milliseconds=500),
            press("Q1", "disagree"),
            wait(),
        ],
        {
            "store": {"Q2": {"notes": "Brass"}, "Q1": {"agree": False}},
            "browser": {},
            "cards": ["Disagree ", "Brass"],
            "count": "1 of 2 answered",
            "saved": SAVED,
        },
    ),
    "a tab opened earlier leaves what another gave": (
        [
            wait(),
            wait(1),
            press("Q1", "agree", tab=1),
            wait(1),
            note("Q1", "Yes!"),
            press("Q2", "agree"),
            wait(),
            reload,
            wait(),
        ],
        {
            "store": {"Q1": {"agree": True, "notes": "Yes!"}, "Q2": {"agree": True}},
            "browser": {},
            "cards": ["Agree Yes!", "Agree "],
            "count": "2 of 2 answered",
            "saved": SAVED,
        },
    ),
    "the store is back: it is sent by itself": (
        [wait(), store(down=True), press("Q1", "disagree"), wait(), store(down=False), wait(milliseconds=15_000)],
        {
            "store": {"Q1": {"agree": False}},
            "browser": {},
            "cards": ["Disagree ", ""],
            "count": "1 of 2 answered",
            "saved": SAVED,
        },
    ),
    "the store is back when the page is opened again": (
        [wait(), store(down=True), press("Q1", "disagree"), wait(), store(down=False), reload, wait()],
        {
            "store": {"Q1": {"agree": False}},
            "browser": {},
            "cards": ["Disagree ", ""],
            "count": "1 of 2 answered",
            "saved": SAVED,
        },
    ),
}


class TestQuestionsPage(unittest.TestCase):
    """What the owner gives is saved, or kept in the browser, and shown when the page is opened again."""

    folder: ClassVar[tempfile.TemporaryDirectory[str]]
    playwright: ClassVar[Playwright]
    chrome: ClassVar[Browser]

    @classmethod
    def setUpClass(cls) -> None:
        """Make the page and start Chrome, with no window."""
        cls.folder = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.playwright = cls.enterClassContext(sync_playwright())
        cls.chrome = cls.enterClassContext(cls.playwright.chromium.launch(channel="chrome"))
        data, cls.page = Path(cls.folder, "open.json"), Path(cls.folder, "page.html")
        data.write_text(json.dumps(ASKED), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            make_page.main(["questions.html", str(data), str(cls.page)])

    def look(self, script: str, steps: list[Step]) -> dict[str, object]:
        """Open the page in two tabs of a fresh browser, each with a clock of its own, take the steps, and look."""
        with self.chrome.new_context() as browser:
            browser.add_init_script(script)
            browser.clock.install()
            tabs = [browser.new_page(), browser.new_page()]
            for tab in tabs:
                tab.goto(self.page.as_uri())
            for step in steps:
                step(tabs)
            return tabs[0].evaluate(LOOK)

    def test_questions_page_succeeds(self) -> None:
        """With the store, it has what was given; the browser keeps only what it hasn't."""
        for name, (steps, expected) in WITH_STORE.items():
            with self.subTest(name):
                # Act
                result = self.look(STORE, steps)

                # Assert
                self.assertEqual(result, expected)

    def test_questions_page_succeeds_with_no_store(self) -> None:
        """The browser keeps it all, and the page says so."""
        for name, (steps, expected) in NO_STORE.items():
            with self.subTest(name):
                # Act
                result = self.look("", steps)

                # Assert
                self.assertEqual(result, {"store": None, "saved": UNSAVED} | expected)

    def test_questions_page_fails_with_the_store_down(self) -> None:
        """The store stays as it was, the browser keeps what was given since, and the page says so."""
        # Arrange
        steps = [wait(), press("Q1", "agree"), wait(), store(down=True), press("Q1", "disagree"), wait()]

        # Act
        result = self.look(STORE, steps)

        # Assert
        expected = {
            "store": {"Q1": {"agree": True}},
            "browser": {"Q1": {"agree": False}},
            "cards": ["Disagree ", ""],
            "count": "1 of 2 answered",
            "saved": UNSAVED,
        }
        self.assertEqual(result, expected)


if __name__ == "__main__":
    unittest.main()
