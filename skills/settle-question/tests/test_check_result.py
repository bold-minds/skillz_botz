# Copyright 2026 Bold Minds
"""The replies check_result.py must pass, and those it must fail."""

from typing import ClassVar

from skill_check import testing
from skill_check.testing import Case

ASK = "Which color is the banner?"
HEAD = f"Result: {{}}\nQuestion: {ASK}\n"
NOTES = "intro\nthe banner is blue\nend\n"
NOTES_FILES = {"notes.txt": NOTES}
NOTES_INPUTS = {"question": ASK, "work": "<root>/notes.txt"}
SETTLED = HEAD.format("settled") + "Answer: blue\n"
DEFAULT = HEAD.format("default") + "Answer: blue\nWhy: easy to undo\n"
PICK = HEAD.format("question") + "Pick: blue\nWhy: hard to undo\n"
RETURNED = HEAD.format("returned") + "Missing: what the banner is for\n"
NEW = "New question: which font; blocks: the banner text\n"


class TestCheck(testing.CheckTests):
    """Each reply, run on the check."""

    SUCCEEDS: ClassVar = {
        "settled by a quote on its line": Case(
            SETTLED + 'Source: "banner is blue" in notes.txt:2\n',
            inputs=NOTES_INPUTS,
            files=NOTES_FILES,
        ),
        "settled by a quote, the work a folder": Case(
            SETTLED + 'Source: "banner is blue" in notes.txt:2\n',
            inputs={"question": ASK, "work": "<root>"},
            files=NOTES_FILES,
        ),
        "settled by a quote in the words file": Case(
            SETTLED + 'Source: "banner is blue" in said.txt:2\n',
            inputs={"question": ASK, "work": "<root>/other", "words": "<root>/said.txt"},
            files={"said.txt": NOTES},
        ),
        "settled by a file and line": Case(SETTLED + "Source: notes.txt:2\n"),
        "settled by a tool": Case(SETTLED + "Source: tool: ynab\n"),
        "default": Case(DEFAULT),
        "question": Case(PICK),
        "returned": Case(RETURNED),
        "question given with other spacing": Case(
            "Result: returned\nQuestion:   Which  color is\tthe banner?\nMissing: a use\n",
            inputs={"question": ASK},
        ),
        "new questions after the lines": Case(RETURNED + NEW + "New question: which size; blocks: the layout\n"),
        "new question with the question result": Case(PICK + NEW),
        "new question after the default lines": Case(DEFAULT + "New question: a; blocks: b\n"),
    }
    FAILS: ClassVar = {
        "empty reply": Case("", breaks=[("reply-exists", "the reply")]),
        "no Result line": Case(f"Question: {ASK}\nMissing: a use\n", breaks=[("reply-has-result", "the reply")]),
        "Result value not one of the four": Case(f"Result: maybe\nQuestion: {ASK}\n", breaks=[("result-value", "1")]),
        "Question not second": Case("Result: returned\nMissing: a use\n", breaks=[("question-second", "2")]),
        "lines out of order": Case(
            HEAD.format("settled") + "Source: tool: ynab\nAnswer: blue\n", breaks=[("lines-in-order", "1")]
        ),
        "Result not first": Case(
            f"Question: {ASK}\nResult: returned\nMissing: a use\n",
            breaks=[("lines-in-order", "1"), ("question-second", "2")],
        ),
        "New question before Missing": Case(
            f"Result: returned\nQuestion: {ASK}\n{NEW}Missing: a use\n", breaks=[("lines-in-order", "1")]
        ),
        "key the skill doesn't have": Case(RETURNED + "Would answer: blue\n", breaks=[("line-form", "4")]),
        "no space after the colon": Case(
            HEAD.format("returned") + "Missing:a use\n",
            breaks=[("line-form", "3"), ("result-lines-needed", "returned lacks Missing")],
        ),
        "key in lower case": Case(RETURNED + "why: because\n", breaks=[("line-form", "4")]),
        "code fence around the reply": Case(
            f"```\n{RETURNED}```\n",
            breaks=[
                ("no-stray-lines", "1"),
                ("no-stray-lines", "5"),
                ("lines-in-order", "1"),
                ("question-second", "2"),
            ],
        ),
        "words that aren't a result line": Case(RETURNED + "That is all.\n", breaks=[("no-stray-lines", "4")]),
        "same key twice": Case(PICK + "Why: again\n", breaks=[("once-each", "Why")]),
        "Result twice": Case(
            RETURNED + "Result: returned\n", breaks=[("lines-in-order", "1"), ("once-each", "Result")]
        ),
        "settled lacks Answer": Case(
            HEAD.format("settled") + "Source: tool: ynab\n", breaks=[("result-lines-needed", "settled lacks Answer")]
        ),
        "settled lacks Source": Case(SETTLED, breaks=[("result-lines-needed", "settled lacks Source")]),
        "default lacks Answer": Case(
            HEAD.format("default") + "Why: easy\n", breaks=[("result-lines-needed", "default lacks Answer")]
        ),
        "default lacks Why": Case(
            HEAD.format("default") + "Answer: blue\n", breaks=[("result-lines-needed", "default lacks Why")]
        ),
        "question lacks Pick": Case(
            HEAD.format("question") + "Why: hard\n", breaks=[("result-lines-needed", "question lacks Pick")]
        ),
        "question lacks Why": Case(
            HEAD.format("question") + "Pick: blue\n", breaks=[("result-lines-needed", "question lacks Why")]
        ),
        "returned lacks Missing": Case(
            HEAD.format("returned"), breaks=[("result-lines-needed", "returned lacks Missing")]
        ),
        "Source in default": Case(
            HEAD.format("default") + "Answer: blue\nSource: tool: ynab\nWhy: easy\n",
            breaks=[("lines-fit-result", "4")],
        ),
        "Answer in question": Case(
            HEAD.format("question") + "Answer: blue\nPick: blue\nWhy: hard\n", breaks=[("lines-fit-result", "3")]
        ),
        "Pick in default": Case(
            HEAD.format("default") + "Answer: blue\nPick: blue\nWhy: easy\n", breaks=[("lines-fit-result", "4")]
        ),
        "Why in settled": Case(SETTLED + "Source: tool: ynab\nWhy: sure\n", breaks=[("lines-fit-result", "5")]),
        "Missing in settled": Case(SETTLED + "Source: tool: ynab\nMissing: more\n", breaks=[("lines-fit-result", "5")]),
        "empty value": Case(HEAD.format("default") + "Answer: blue\nWhy:\n", breaks=[("no-empty-value", "4")]),
        "empty value after the colon and space": Case(
            HEAD.format("default") + "Answer: blue\nWhy: \n", breaks=[("no-empty-value", "4")]
        ),
        "New question without blocks": Case(
            RETURNED + "New question: which font\n", breaks=[("new-question-form", "4")]
        ),
        "New question with nothing blocked": Case(
            RETURNED + "New question: which font; blocks: \n", breaks=[("new-question-form", "4")]
        ),
        "New question with nothing to choose": Case(
            RETURNED + "New question: ; blocks: the text\n", breaks=[("new-question-form", "4")]
        ),
        "Source in no form": Case(SETTLED + "Source: somewhere\n", breaks=[("source-form", "4")]),
        "Source file with no line": Case(SETTLED + "Source: notes.txt\n", breaks=[("source-form", "4")]),
        "Source tool with no name": Case(SETTLED + "Source: tool:\n", breaks=[("source-form", "4")]),
        "Source quote with no file": Case(SETTLED + 'Source: "blue"\n', breaks=[("source-form", "4")]),
        "Question changed": Case(
            "Result: returned\nQuestion: Which colour?\nMissing: a use\n",
            inputs={"question": ASK},
            breaks=[("question-as-given", "2")],
        ),
        "Question cut short": Case(
            "Result: returned\nQuestion: Which color\nMissing: a use\n",
            inputs={"question": ASK},
            breaks=[("question-as-given", "2")],
        ),
        "quote not on that line": Case(
            SETTLED + 'Source: "banner is blue" in notes.txt:3\n',
            inputs=NOTES_INPUTS,
            files=NOTES_FILES,
            breaks=[("quote-in-file", "4")],
        ),
        "quote line past the end": Case(
            SETTLED + 'Source: "banner is blue" in notes.txt:4\n',
            inputs=NOTES_INPUTS,
            files=NOTES_FILES,
            breaks=[("quote-in-file", "4")],
        ),
        "quote line zero": Case(
            SETTLED + 'Source: "banner is blue" in notes.txt:0\n',
            inputs=NOTES_INPUTS,
            files=NOTES_FILES,
            breaks=[("quote-in-file", "4")],
        ),
        "quote not in the file": Case(
            SETTLED + 'Source: "banner is red" in notes.txt:2\n',
            inputs=NOTES_INPUTS,
            files=NOTES_FILES,
            breaks=[("quote-in-file", "4")],
        ),
        "quoted file missing": Case(
            SETTLED + 'Source: "banner is blue" in gone.txt:2\n',
            inputs={"question": ASK, "work": "<root>"},
            breaks=[("quote-in-file", "4")],
        ),
        "quoted file not text": Case(
            SETTLED + 'Source: "blue" in notes.txt:1\n',
            inputs=NOTES_INPUTS,
            files={"notes.txt": "blue \udcff\n"},
            breaks=[("quote-in-file", "4")],
        ),
    }
