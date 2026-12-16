#!/usr/bin/env -S uv run --script
# Copyright 2026 Bold Minds
# /// script
# requires-python = "==3.14.*"
# dependencies = ["jinja2==3.1.6", "defusedxml==0.7.1"]
# ///
"""Turn a skill's JSON into a page the owner reads and comments on: one self-contained file, every page in one look.

Usage (the first line runs it through uv, which fetches the pinned Python and packages):
    make_page.py <page.html> <data.json> <out.html> [<name>=<file> ...]

- `<page.html>` is a Jinja2 template that extends `skillz.html` and fills its blocks `title` and `body`, with the macros
  of `parts.html`. Both are in page/ beside this script, and so is `questions.html`, the page of questions and picks,
  which is found by its name alone.
- The top-level keys of `<data.json>` are the template's variables. Each `<name>=<file>` adds one more: the parsed JSON
  of a `.json` file, the text of any other. `<name>[]=<file>`, given once or more, adds one list, in the order given.

The page names the sha256 of all that data in `<meta name="made-from">`, so it changes when the data does, and not when
the template does. Prints `Page: <out.html>` and exits 0; else prints one line saying what is wrong, and exits 1.
"""

import argparse
import hashlib
import json
import re
import sys
import traceback
from pathlib import Path
from typing import TYPE_CHECKING, Any

import jinja2
from defusedxml import DefusedXmlException, ElementTree
from markupsafe import Markup

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element

PAGE = Path(__file__).resolve().parent / "page"
# all a drawing may hold: none of these runs, or styles the page around it
SHAPES = ("rect", "circle", "ellipse", "line", "polyline", "polygon", "path", "text", "tspan")
DRAWN = (*SHAPES, "svg", "g", "defs", "marker", "use", "title", "desc")
# what an attribute may not be: a script, or a look of its own over the page's; HTML reads capitals as small letters
NOT_ITS_OWN = re.compile(r"on|(style|class)$", re.IGNORECASE)
# what reaches outside: an address, an image, a url() that isn't a place in the drawing, or a backslash that hides one
OUTSIDE = re.compile(r"//|\\|image[-\w]*\(|url\(\s*+['\"]?+(?!#)", re.IGNORECASE)


def read(path: Path) -> Any:  # ruff: ignore[any-type]: whatever JSON the file holds
    """Read a file: what the JSON holds in a .json file, the text of any other.

    Raises:
        ValueError: It can't be read as that; names the file, and the line in it when it isn't JSON.

    """
    try:
        text = path.read_text(encoding="utf-8")
        return json.loads(text) if path.suffix == ".json" else text
    except ValueError as error:
        message = f"{path}: {error}"
        raise ValueError(message) from error


def gather(data: Path, pairs: list[str]) -> dict[str, Any]:
    """Read a template's variables: the data's top-level keys, then each `<name>=<file>` and `<name>[]=<file>`.

    Raises:
        TypeError: The data has no keys.
        ValueError: A file can't be read, or a pair names none.

    """
    values = read(data)
    if not isinstance(values, dict):
        message = f"{data}: isn't a JSON object"
        raise TypeError(message)
    added: dict[str, Any] = {}
    lists: dict[str, list[Any]] = {}
    for pair in pairs:
        name, _, file = pair.partition("=")
        if not file:
            message = f"{pair!r} isn't <name>=<file>"
            raise ValueError(message)
        if name.endswith("[]"):
            lists.setdefault(name.removesuffix("[]"), []).append(read(Path(file)))
        else:
            added[name] = read(Path(file))
    return values | added | lists


def refused(element: Element) -> list[str]:
    """Name what an SVG's element holds that a page mustn't: what isn't DRAWN, what is NOT_ITS_OWN, a link OUTSIDE."""
    found = [] if element.tag in DRAWN else [f"<{element.tag}>, which isn't one of {', '.join(DRAWN)}"]
    for name, value in element.items():
        if NOT_ITS_OWN.match(name):
            found.append(f"the attribute {name}")
        if OUTSIDE.search(value) or (name.lower() == "href" and not value.startswith("#")):
            found.append(f"the outside link {value}")
    return found


def paint(svg: str, groups: dict[str, list[str]], caption: str) -> Markup:
    """Let an SVG through as markup, each part that a group names in the class of the group's place: c1 for the first.

    Raises:
        ValueError: It can't be read, holds what a page mustn't, or lacks a part that a group names; names the drawing
            by its caption.

    """
    try:
        root = ElementTree.fromstring(svg)
    except (ElementTree.ParseError, DefusedXmlException) as error:
        message = f"the drawing {caption!r} isn't an SVG that can be read: {error}"
        raise ValueError(message) from error
    for element in root.iter():  # in a page an SVG's names have no namespace
        element.tag = element.tag.rpartition("}")[2]
        element.attrib = {name.rpartition("}")[2]: value for name, value in element.items()}
    problems = [f"holds {what}" for element in root.iter() for what in refused(element)]
    parts = {part.get("data-part"): part for part in root.iter("g")}
    for place, (group, names) in enumerate(groups.items(), 1):
        for name in names:
            if name in parts:
                parts[name].set("class", f"c{place}")
            else:
                problems.append(f"has no part {name!r}, which {group!r} names")
    if problems:
        message = f"the drawing {caption!r} {problems[0]}"
        raise ValueError(message)
    painted = ElementTree.tostring(root, encoding="unicode", short_empty_elements=False)
    return Markup(painted)  # ruff: ignore[unsafe-markup-use]: checked above, with each text and value escaped again


def render(page: Path, values: dict[str, Any]) -> str:
    """Fill a template with its variables and the stamp of what they hold.

    Raises:
        ValueError: The template can't be read or filled; names its line.

    """
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader([PAGE, page.parent]),  # a made questions.html is never taken for the template
        autoescape=True,
        undefined=jinja2.StrictUndefined,
        trim_blocks=True,
    )
    env.filters["paint"] = paint
    stamp = hashlib.sha256(json.dumps(values).encode()).hexdigest()
    try:
        return env.get_template(page.name).render(values | {"made_from": stamp})
    except Exception as error:  # a template's own expressions can raise anything
        # Jinja2 puts the templates' own lines in the traceback: the page's last one is where it went wrong
        frames = traceback.extract_tb(error.__traceback__)
        lines = [f", line {frame.lineno}" for frame in frames if Path(frame.filename).name == page.name]
        message = f"{page}: {error}{lines[-1] if lines else ''}"
        raise ValueError(message) from error


def main(argv: list[str] | None = None) -> int:
    """Make the page named on the command line; prints `Page: <out.html>`, or the line that says what is wrong."""
    parser = argparse.ArgumentParser(prog="make-page", description="Turn a skill's JSON into a page the owner reads.")
    parser.add_argument("page", type=Path, help="the template, which extends skillz.html; or questions.html")
    parser.add_argument("data", type=Path, help="the JSON whose top-level keys are the template's variables")
    parser.add_argument("out", type=Path, help="the page to write")
    parser.add_argument("added", nargs="*", help="<name>=<file> for one more variable, <name>[]=<file> for a list")
    args = parser.parse_args(argv)
    line, code = f"Page: {args.out}", 0
    try:
        args.out.write_text(render(args.page, gather(args.data, args.added)), encoding="utf-8")
    except OSError as error:
        line, code = f"make-page: {error.filename}: {error.strerror}", 1
    except (TypeError, ValueError) as error:
        line, code = f"make-page: {error}", 1
    sys.stdout.write(f"{line}\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
