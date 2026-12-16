# Copyright 2026 Bold Minds
"""Unit tests for tools/make_page.py: each case's files in a fresh folder, then what main() prints and the page."""

import contextlib
import hashlib
import io
import re
import tempfile
import unittest
from pathlib import Path

from tools import make_page

MACROS = '{% from "parts.html" import card, facts, table, steps, code, quote, drawing %}\n'
BASE = '{% extends "skillz.html" %}{% block title %}{{ name }}{% endblock %}{% block body %}<p>Hi</p>{% endblock %}'
STAMP = "{{ made_from }}"
FAIR = '{"name": "Fair"}'
FAIR_STAMP = hashlib.sha256(FAIR.encode()).hexdigest()
ESCAPED = "&lt;b&gt; &amp; &#34;c&#34;"  # what `<b> & "c"` must become

# a drawing with what a page doesn't need (the XML's own first line, a comment, namespaces) and links inside it
FIELD = """<?xml version="1.0"?><!-- from above --><svg xmlns="http://www.w3.org/2000/svg"
 xmlns:xlink="http://www.w3.org/1999/xlink"><path marker-end="url( '#m')"/>
<g data-part="Tent"><rect/><text>a &lt; b</text></g>
<g data-part="Gate"><use xlink:href="#m"/></g></svg>"""
FIELD_PAINTED = """<svg><path marker-end="url( '#m')"></path>
<g data-part="Tent" class="c2"><rect></rect><text>a &lt; b</text></g>
<g data-part="Gate"><use href="#m"></use></g></svg>"""
TILL = '<svg><g data-part="Till"><g data-part="Cups"><path/></g></g></svg>'
TILL_PAINTED = '<svg><g data-part="Till" class="c1"><g data-part="Cups" class="c2"><path></path></g></g></svg>'


def page(title: str, stamp: str, body: str) -> str:
    """Build a page as the base lays it out, less its styles."""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="made-from" content="{stamp}">
</head>
<body>
<main>
<h1>{title}</h1>
{body}</main>
</body>
</html>"""


# Each case: the files, beside an empty data.json, what is added, and the page, less its styles.
MADE = {
    "the base shows the title twice and the body, and is stamped": (
        {"page.html": BASE, "data.json": FAIR},
        [],
        page("Fair", FAIR_STAMP, "<p>Hi</p>"),
    ),
    "card": (
        {"page.html": MACROS + "{% call card('<b> & \"c\"', 'one') %}<p>{{ 1 + 1 }}</p>{% endcall %}"},
        [],
        f'<section class="card" id="one">\n<h3><a href="#one">{ESCAPED}</a></h3>\n<p>2</p>\n</section>\n',
    ),
    "a card in a group's colour": (
        {"page.html": MACROS + "{% call card('Friday', 'one', 2) %}{% endcall %}"},
        [],
        '<section class="card c2" id="one">\n<h3><a href="#one">Friday</a></h3>\n\n</section>\n',
    ),
    "facts": (
        {"page.html": MACROS + "{{ facts([['When', '<b> & \"c\"'], ['Where', 2]]) }}"},
        [],
        f'<dl class="facts">\n<div><dt>When</dt><dd>{ESCAPED}</dd></div>\n<div><dt>Where</dt><dd>2</dd></div>\n</dl>\n',
    ),
    "table": (
        {"page.html": MACROS + "{{ table(['What', '\"How\"'], [['Tea', '<b> & \"c\"'], ['Cake', 2]]) }}"},
        [],
        f"""<table>
<thead><tr><th scope="col">What</th><th scope="col">&#34;How&#34;</th></tr></thead>
<tbody>
<tr><td data-head="What"><div>Tea</div></td><td data-head="&#34;How&#34;"><div>{ESCAPED}</div></td></tr>
<tr><td data-head="What"><div>Cake</div></td><td data-head="&#34;How&#34;"><div>2</div></td></tr>
</tbody>
</table>
""",
    ),
    "steps": (
        {"page.html": MACROS + "{{ steps([{'title': '<b> & \"c\"', 'id': 'one'}]) }}"},
        [],
        f'<ol class="steps">\n<li><a href="#one">{ESCAPED}</a></li>\n</ol>\n',
    ),
    "a list with nothing in it": (
        {"page.html": MACROS + "{{ facts([]) }}{{ table(['What'], []) }}{{ steps([]) }}"},
        [],
        '<p class="none">None.</p>\n' * 3,
    ),
    "code keeps its layout": (
        {"page.html": MACROS + "{{ code('  <b> & \"c\"\\n\\tx', 'a.txt') }}"},
        [],
        f'<figure class="code"><figcaption>a.txt</figcaption><pre><code>  {ESCAPED}\n\tx</code></pre></figure>\n',
    ),
    "quote": (
        {"page.html": MACROS + "{{ quote('<b> & \"c\"', 'words.md') }}"},
        [],
        f"""<figure class="quote">
<blockquote>{ESCAPED}</blockquote>
<figcaption>The owner&rsquo;s words, words.md</figcaption>
</figure>
""",
    ),
    "a group has one colour in two drawings, and a key only where it has a part": (
        {
            "page.html": MACROS + "{% for groups in days %}"
            "{{ drawing(drawings[loop.index0], '<b> & \"c\"', groups, 'Day') }}{% endfor %}",
            "data.json": '{"days": [{"Fri": [], "<Sat>": ["Tent"]}, {"Fri": ["Till"], "<Sat>": ["Cups"]}]}',
            "field.svg": FIELD,
            "till.svg": TILL,
        },
        ["drawings[]=field.svg", "drawings[]=till.svg"],
        f"""<figure class="drawing">
{FIELD_PAINTED}
<figcaption>{ESCAPED}</figcaption>
<ul class="key"><li>Day</li>
<li class="c2">&lt;Sat&gt;</li>
</ul>
</figure>
<figure class="drawing">
{TILL_PAINTED}
<figcaption>{ESCAPED}</figcaption>
<ul class="key"><li>Day</li>
<li class="c1">Fri</li>
<li class="c2">&lt;Sat&gt;</li>
</ul>
</figure>
""",
    ),
    "a drawing with no groups has no key": (
        {"page.html": MACROS + "{{ drawing('<svg></svg>', 'The field', {}, '') }}"},
        [],
        '<figure class="drawing">\n<svg></svg>\n<figcaption>The field</figcaption>\n</figure>\n',
    ),
    "added files: JSON parsed, any other as text, and a list in the order given": (
        {
            "page.html": "{{ name }} {{ cost.tea }} {{ sign }} {{ all }}",
            "data.json": FAIR,
            "b.json": '{"tea": 2}',
            "a.txt": "Shut <it>",
        },
        ["cost=b.json", "sign=a.txt", "all=a.txt", "all[]=b.json", "all[]=a.txt"],
        "Fair 2 Shut &lt;it&gt; [{&#39;tea&#39;: 2}, &#39;Shut &lt;it&gt;&#39;]",
    ),
    "the stamp is of the data": ({"page.html": STAMP, "data.json": FAIR}, [], FAIR_STAMP),
    "the stamp stays when the template changes": (
        {"page.html": f"The {STAMP}", "data.json": FAIR},
        [],
        f"The {FAIR_STAMP}",
    ),
    "the stamp changes with the data": (
        {"page.html": STAMP, "data.json": '{"name": "Fairs"}'},
        [],
        hashlib.sha256(b'{"name": "Fairs"}').hexdigest(),
    ),
    "the stamp changes with an added file": (
        {"page.html": STAMP, "data.json": FAIR, "a.txt": "Shut it"},
        ["sign=a.txt"],
        hashlib.sha256(b'{"name": "Fair", "sign": "Shut it"}').hexdigest(),
    ),
}

ASKED = '{"title": "Fair", "questions": [{"id": "Q1", "question": "Cake?", "pick": "<No>", "why": "Rules"}]}'
QUESTIONS = """\
<p class="lede">Agree with the pick or not, and add notes if you want to. It all saves by itself.</p>
<section class="card" id="Q1">
<h3><a href="#Q1">Q1: Cake?</a></h3>
<p class="pick">Pick: &lt;No&gt;</p>
<p class="sub">Rules</p>
<div class="acts">
<button type="button" class="agree" aria-pressed="false">Agree</button>
<button type="button" class="disagree" aria-pressed="false">Disagree</button>
</div>
<label>Notes, if you want<textarea class="notes" rows="1"></textarea></label>

</section>
<div class="bar"><div><p id="count"></p><p id="saved" role="status"></p></div></div>
"""

# Each case: the files, beside an empty data.json, what is added, and what is wrong.
REFUSED = {
    "the data isn't JSON": (
        {"page.html": "", "data.json": '{\n"name"}'},
        [],
        "data.json: Expecting ':' delimiter: line 2 column 7 (char 8)",
    ),
    "the data isn't an object": ({"page.html": "", "data.json": "[]"}, [], "data.json: isn't a JSON object"),
    "an added file isn't JSON": (
        {"page.html": "", "b.json": "\n\n"},
        ["cost=b.json"],
        "b.json: Expecting value: line 3 column 1 (char 2)",
    ),
    "an added file isn't UTF-8": (
        {"page.html": "", "a.txt": "\udcff"},
        ["sign=a.txt"],
        "a.txt: 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte",
    ),
    "an added file isn't there": ({"page.html": ""}, ["sign=a.txt"], "a.txt: No such file or directory"),
    "what is added names no file": ({"page.html": ""}, ["sign"], "'sign' isn't <name>=<file>"),
    "a name the template uses isn't there": (
        {"page.html": "Hi\n{{ name }}\n"},
        [],
        "page.html: 'name' is undefined, line 2",
    ),
    "a macro lacks what it shows: the line is the page's": (
        {"page.html": f"{MACROS}\n{{{{ steps([{{'id': 'one'}}]) }}}}"},
        [],
        "page.html: 'dict object' has no attribute 'title', line 3",
    ),
    "an expression that can't be worked out: the line is the last one reached": (
        {
            "page.html": '{% extends "skillz.html" %}\n{% block title %}x{% endblock %}\n'
            "{% block body %}{{ 1 / 0 }}{% endblock %}"
        },
        [],
        "page.html: division by zero, line 3",
    ),
    "the template can't be read": (
        {"page.html": "Hi\n{% if %}"},
        [],
        "page.html: Expected an expression, got 'end of statement block', line 2",
    ),
}

# Each case: the SVG, and what is wrong with the drawing; its group names the part Tent.
NOT_DRAWN = "rect, circle, ellipse, line, polyline, polygon, path, text, tspan, svg, g, defs, marker, use, title, desc"
BROKEN = {
    "a script": ("<svg><SCRIPT/></svg>", f"holds <SCRIPT>, which isn't one of {NOT_DRAWN}"),
    "a page inside it": (
        '<svg><foreignObject><iframe srcdoc="x"/></foreignObject></svg>',
        f"holds <foreignObject>, which isn't one of {NOT_DRAWN}",
    ),
    "an on... attribute": ('<svg><g ONload="x()"/></svg>', "holds the attribute ONload"),
    "a style of its own": ('<svg><g Style="position: fixed"/></svg>', "holds the attribute Style"),
    "a class of its own": ('<svg><g class="c3"/></svg>', "holds the attribute class"),
    "a link that runs": (
        '<svg xmlns:x="http://www.w3.org/1999/xlink"><use x:HREF="javascript:x()"/></svg>',
        "holds the outside link javascript:x()",
    ),
    "an address": ('<svg><g cursor="a //b.test"/></svg>', "holds the outside link a //b.test"),
    "a file": ("<svg><g mask=\"URL( 'a.svg#b')\"/></svg>", "holds the outside link URL( 'a.svg#b')"),
    "an image": ("<svg><g mask=\"image-set('http:a')\"/></svg>", "holds the outside link image-set('http:a')"),
    "a hidden link": ('<svg><g mask="u\\72l(a.svg)"/></svg>', "holds the outside link u\\72l(a.svg)"),
    "a part that isn't there": ("<svg/>", "has no part 'Tent', which 'Friday' names"),
    "not XML": ("<svg>", "isn't an SVG that can be read: no element found: line 1, column 5"),
    "an entity": (
        '<!DOCTYPE svg [<!ENTITY a "b">]><svg>&a;</svg>',
        "isn't an SVG that can be read: EntitiesForbidden(name='a', system_id=None, public_id=None)",
    ),
}


def run(folder: str, files: dict[str, str], added: list[str], template: str = "page.html") -> tuple[int, str, str]:
    """Write the case's files and run main() in their folder.

    Gives the exit code, what it printed, and the page, with no script and less the styles and the blank lines first.
    """
    for name, text in ({"data.json": "{}"} | files).items():
        (Path(folder) / name).write_text(text, encoding="utf-8", errors="surrogateescape")  # "\udcff" is the byte ff
    printed = io.StringIO()
    with contextlib.chdir(folder), contextlib.redirect_stdout(printed):
        code = make_page.main([template, "data.json", "out.html", *added])
    made = "".join(out.read_text(encoding="utf-8") for out in Path(folder).glob("out.html"))
    return code, printed.getvalue(), re.sub(r"\A\n+|<(style|script)>\n.*</\1>\n", "", made, flags=re.DOTALL)


class TestMain(unittest.TestCase):
    """main() writes the page and prints its path, or prints what is wrong and writes none."""

    def test_main_succeeds(self) -> None:
        """The page holds what the template and its data say."""
        for name, (files, added, made) in MADE.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Act
                result = run(folder, files, added)

                # Assert
                self.assertEqual(result, (0, "Page: out.html\n", made))

    def test_main_succeeds_with_the_questions_page(self) -> None:
        """Found by its name alone, though a page of that name is in the folder, it has a card for each question."""
        with tempfile.TemporaryDirectory() as folder:
            # Arrange
            made = page("Questions on Fair", hashlib.sha256(ASKED.encode()).hexdigest(), QUESTIONS)
            files = {"data.json": ASKED, "questions.html": "made before"}

            # Act
            result = run(folder, files, [], "questions.html")

            # Assert
            self.assertEqual(result, (0, "Page: out.html\n", made))

    def test_main_fails(self) -> None:
        """One line names the file, and the line in it where there is one."""
        for name, (files, added, line) in REFUSED.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Act
                result = run(folder, files, added)

                # Assert
                self.assertEqual(result, (1, f"make-page: {line}\n", ""))

    def test_main_fails_with_a_broken_drawing(self) -> None:
        """The line names the drawing by its caption, and the template's line that shows it."""
        for name, (svg, problem) in BROKEN.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # Arrange
                template = MACROS + "{{ drawing(svg, 'The field', {'Friday': ['Tent']}, 'Day') }}"
                line = f"make-page: page.html: the drawing 'The field' {problem}, line 2\n"

                # Act
                result = run(folder, {"page.html": template, "field.svg": svg}, ["svg=field.svg"])

                # Assert
                self.assertEqual(result, (1, line, ""))


if __name__ == "__main__":
    unittest.main()
