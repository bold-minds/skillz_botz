# Copyright 2026 Bold Minds
"""The replies check_result.py must pass, and those it must fail."""

from typing import ClassVar

from skill_check import testing
from skill_check.testing import Case

ASKED = "Which format?"
NOTES = {"notes.md": "first\nwe will use JSON here\n"}
DEFAULT = "Result: default\nQuestion: q\nAnswer: a\nWhy: w"
VALID = "Result: returned\nQuestion: q\nLacks: what waits for it"


class TestCheck(testing.CheckTests):
    """Each reply, run on the check."""

    SUCCEEDS: ClassVar = {
        # skill_check tries a `Missing:` line for every input; work and words may be none, so these two take its place
        "only that work is missing": Case(VALID),
        "only that words is missing": Case(VALID),
        "only that question is missing": Case("Missing: question: what must be chosen"),
        "settled by a quote": Case(
            f'Result: settled\nQuestion: {ASKED}\nAnswer: JSON\nSource: "use JSON" in <root>/notes.md:2',
            inputs={"question": ASKED},
            files=NOTES,
        ),
        "settled by a file line": Case(
            "Result: settled\nQuestion: q\nAnswer: JSON\nSource: <root>/notes.md:2", files=NOTES
        ),
        "settled by a tool": Case("Result: settled\nQuestion: q\nAnswer: a\nSource: tool: grep"),
        "default": Case(DEFAULT),
        "question with a pick": Case("Result: question\nQuestion: q\nPick: Use JSON.\nWhy: it is hard to undo"),
        "a pick that is a form, in backticks": Case(
            "Result: question\nQuestion: q\nPick: Name it `<type>/<slug>`, with `args: [a]`.\nWhy: w"
        ),
        "returned": Case(VALID),
        "question given with other spaces": Case(
            "Result: default\nQuestion: Which   format?\nAnswer: a\nWhy: w", inputs={"question": ASKED}
        ),
        "new questions after the lines": Case(
            f"{DEFAULT}\nNew question: the colour; blocks: the theme\nNew question: the font; blocks: the page"
        ),
        "returned with a new question": Case(f"{VALID}\nNew question: the colour; blocks: the theme"),
    }
    FAILS: ClassVar = {
        "no reply": Case("", breaks=[("result-first", "reply")]),
        "text before the result": Case(
            f"Here it is\n{DEFAULT}", breaks=[("result-first", "reply"), ("lines-in-order", "reply")]
        ),
        "question not second": Case(
            "Result: default\nAnswer: a\nQuestion: q\nWhy: w",
            breaks=[("result-first", "reply"), ("lines-in-order", "reply")],
        ),
        "code fence around the lines": Case(
            f"```\n{DEFAULT}\n```", breaks=[("result-first", "reply"), ("lines-in-order", "reply")]
        ),
        "a would answer line": Case(
            f"{DEFAULT}\nWould answer: some tool; a thing", breaks=[("lines-in-order", "reply")]
        ),
        "a new question before a line": Case(
            "Result: default\nQuestion: q\nNew question: c; blocks: t\nAnswer: a\nWhy: w",
            breaks=[("lines-in-order", "reply")],
        ),
        "why before answer": Case(
            "Result: default\nQuestion: q\nWhy: w\nAnswer: a", breaks=[("lines-in-order", "reply")]
        ),
        "result of another word": Case("Result: maybe\nQuestion: q\nAnswer: a", breaks=[("result-value", "maybe")]),
        "a line with no value": Case(
            "Result: default\nQuestion: q\nAnswer: a\nWhy:", breaks=[("line-has-value", "Why")]
        ),
        "answer twice": Case(
            "Result: default\nQuestion: q\nAnswer: a\nAnswer: b\nWhy: w", breaks=[("line-once", "Answer")]
        ),
        "question changed": Case(
            "Result: default\nQuestion: Which colour?\nAnswer: a\nWhy: w",
            inputs={"question": ASKED},
            breaks=[("question-as-given", "Question")],
        ),
        "settled with no source": Case(
            "Result: settled\nQuestion: q\nAnswer: a", breaks=[("result-lines", "settled lacks Source")]
        ),
        "settled with no answer": Case(
            "Result: settled\nQuestion: q\nSource: tool: grep", breaks=[("result-lines", "settled lacks Answer")]
        ),
        "default with no why": Case(
            "Result: default\nQuestion: q\nAnswer: a", breaks=[("result-lines", "default lacks Why")]
        ),
        "question with no why": Case(
            "Result: question\nQuestion: q\nPick: p", breaks=[("result-lines", "question lacks Why")]
        ),
        "returned with no lacks": Case(
            "Result: returned\nQuestion: q", breaks=[("result-lines", "returned lacks Lacks")]
        ),
        "default takes a source": Case(
            "Result: default\nQuestion: q\nAnswer: a\nSource: tool: grep\nWhy: w", breaks=[("own-lines", "Source")]
        ),
        "returned takes a pick": Case(
            "Result: returned\nQuestion: q\nPick: p\nLacks: what waits for it", breaks=[("own-lines", "Pick")]
        ),
        "missing with a result": Case(
            f"{VALID}\nMissing: question: a value", breaks=[("lacks-not-missing", "Missing: question: a value")]
        ),
        "missing of work": Case("Missing: work: a value", breaks=[("lacks-not-missing", "Missing: work: a value")]),
        "a question line": Case(
            "Q1: Which one? Pick: this", breaks=[("lacks-not-missing", "Q1: Which one? Pick: this")]
        ),
        "source of a relative file": Case(
            'Result: settled\nQuestion: q\nAnswer: a\nSource: "x" in notes.md:2',
            breaks=[("source-form", '"x" in notes.md:2')],
        ),
        "source with no place": Case(
            "Result: settled\nQuestion: q\nAnswer: a\nSource: the notes", breaks=[("source-form", "the notes")]
        ),
        "source file not there": Case(
            "Result: settled\nQuestion: q\nAnswer: a\nSource: <root>/gone.md:1",
            breaks=[("source-quote-found", "<root>/gone.md")],
        ),
        "source file not text": Case(
            "Result: settled\nQuestion: q\nAnswer: a\nSource: <root>/raw.bin:1",
            files={"raw.bin": "\udcff"},
            breaks=[("source-quote-found", "<root>/raw.bin")],
        ),
        "source line past the file": Case(
            "Result: settled\nQuestion: q\nAnswer: a\nSource: <root>/notes.md:3",
            files=NOTES,
            breaks=[("source-quote-found", "<root>/notes.md")],
        ),
        "source line is zero": Case(
            "Result: settled\nQuestion: q\nAnswer: a\nSource: <root>/notes.md:0",
            files=NOTES,
            breaks=[("source-quote-found", "<root>/notes.md")],
        ),
        "quote not on the line": Case(
            'Result: settled\nQuestion: q\nAnswer: a\nSource: "use XML" in <root>/notes.md:2',
            files=NOTES,
            breaks=[("source-quote-found", "<root>/notes.md")],
        ),
        "pick with a blank": Case(
            "Result: question\nQuestion: q\nPick: use <format>\nWhy: w", breaks=[("pick-complete", "use <format>")]
        ),
        "pick with underscores": Case(
            "Result: question\nQuestion: q\nPick: use ___\nWhy: w", breaks=[("pick-complete", "use ___")]
        ),
        "pick left as to be decided": Case(
            "Result: question\nQuestion: q\nPick: TBD\nWhy: w", breaks=[("pick-complete", "TBD")]
        ),
        "question with no pick": Case(
            "Result: question\nQuestion: q\nWhy: w", breaks=[("result-lines", "question lacks Pick")]
        ),
        "default with no answer": Case(
            "Result: default\nQuestion: q\nWhy: w", breaks=[("result-lines", "default lacks Answer")]
        ),
        "settled takes a why": Case(
            "Result: settled\nQuestion: q\nAnswer: a\nSource: tool: grep\nWhy: w", breaks=[("own-lines", "Why")]
        ),
        "default takes a lacks": Case(
            "Result: default\nQuestion: q\nAnswer: a\nWhy: w\nLacks: x", breaks=[("own-lines", "Lacks")]
        ),
        "question takes an answer": Case(
            "Result: question\nQuestion: q\nAnswer: a\nPick: p\nWhy: w", breaks=[("own-lines", "Answer")]
        ),
        "a question line beside a result": Case(
            f"{VALID}\nQ1: Which one? Pick: this",
            breaks=[("lacks-not-missing", "Q1: Which one? Pick: this")],
        ),
        "new question without blocks": Case(
            f"{DEFAULT}\nNew question: the colour", breaks=[("new-question-form", "the colour")]
        ),
    }
