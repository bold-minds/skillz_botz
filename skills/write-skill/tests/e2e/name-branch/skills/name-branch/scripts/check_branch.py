#!/usr/bin/env python3
# Copyright 2026 Bold Minds
"""Check a branch name: check_branch.py <name>. Prints OK, or what is wrong with it."""

import re
import sys

TYPES = ("feat", "fix", "chore")
MAX_WORDS = 5


def problems(name: str) -> list[str]:
    """Find what is wrong with a branch name.

    Returns:
        A line per problem.

    """
    kind, _, slug = name.partition("/")
    found = []
    if kind not in TYPES:
        found.append(f"type {kind!r} isn't one of {', '.join(TYPES)}")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
        found.append(f"slug {slug!r} isn't lowercase words joined by hyphens")
    if len(slug.split("-")) > MAX_WORDS:
        found.append(f"slug {slug!r} has more than {MAX_WORDS} words")
    return found


if __name__ == "__main__":
    lines = problems(sys.argv[1])
    sys.stdout.write("".join(f"{line}\n" for line in lines) or "OK\n")
    sys.exit(1 if lines else 0)
