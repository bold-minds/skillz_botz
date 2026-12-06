#!/usr/bin/env python3
"""Check a settle-question reply ends with the result lines every caller reads.

Usage: python3 check-result.py <output folder | reply file | ->
  output folder: holds result.md, the saved reply;  -: the reply on stdin.

Fails:
  - no `Result:` line, or anything but result lines after the last one (a code fence counts);
  - a result other than settled, default, question, returned;
  - `Question:` not the second line, or a line given twice that may appear once;
  - a line its result doesn't take, or a line its result needs missing;
  - an empty value; a `Would answer:` without `<mcp>; <what>`;
    a `New question:` without `<what>; blocks: <what>`.
Prints each FAIL, then `FAILS: <n>` last; exits 1 when n > 0.
"""
import os
import re
import sys

KEYS = ("Result", "Question", "Answer", "Source", "Pick", "Why", "Missing", "Would answer", "New question")
ONCE = KEYS[:7]
NEEDS = {
    "settled": {"Answer", "Source"},
    "default": {"Answer", "Why"},
    "question": {"Pick", "Why"},
    "returned": {"Missing"},
}
TAKES = {
    "Answer": {"settled", "default"},
    "Source": {"settled"},
    "Pick": {"question"},
    "Why": {"default", "question"},
    "Missing": {"returned"},
    "Would answer": {"default", "question"},
}
LINE = re.compile(r"^(%s):\s*(.*?)\s*$" % "|".join(re.escape(k) for k in KEYS))


def read(arg):
    if arg == "-":
        return sys.stdin.read()
    path = os.path.join(arg, "result.md") if os.path.isdir(arg) else arg
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def check(text):
    if text is None:
        return ["no reply found (expected <folder>/result.md, a file, or stdin)"]
    lines = text.rstrip().splitlines()
    starts = [i for i, l in enumerate(lines) if l.startswith("Result:")]
    if not starts:
        return ["no `Result:` line"]
    block = [l for l in lines[starts[-1]:] if l.strip()]
    fails, seen = [], []
    for l in block:
        m = LINE.match(l)
        if not m:
            fails.append(f"not a result line, after `Result:`: {l!r}")
            continue
        key, val = m.groups()
        if not val:
            fails.append(f"`{key}:` is empty")
        if key in ONCE and key in seen:
            fails.append(f"`{key}:` given twice")
        if key == "Would answer" and not re.match(r"^[^;]+;\s*\S", val):
            fails.append(f"`Would answer:` isn't `<mcp>; <what it would answer>`: {val!r}")
        if key == "New question" and not re.match(r"^[^;]+;\s*blocks:\s*\S", val):
            fails.append(f"`New question:` isn't `<what>; blocks: <what>`: {val!r}")
        seen.append(key)
    result = LINE.match(block[0]).group(2) if LINE.match(block[0]) else ""
    if result not in NEEDS:
        fails.append(f"result {result!r} isn't settled, default, question or returned")
        return fails
    if len(seen) < 2 or seen[1] != "Question":
        fails.append("`Question:` isn't the line after `Result:`")
    for key in NEEDS[result] - set(seen):
        fails.append(f"{result} needs `{key}:`")
    for key, results in TAKES.items():
        if key in seen and result not in results:
            fails.append(f"{result} doesn't take `{key}:`")
    return fails


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    fails = check(read(sys.argv[1]))
    for f in fails:
        print(f"FAIL {f}")
    print(f"FAILS: {len(fails)}")
    sys.exit(1 if fails else 0)
