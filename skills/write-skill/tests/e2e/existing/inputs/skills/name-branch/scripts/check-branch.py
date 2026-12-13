"""Check a branch name is <type>/<slug>: type feat, fix or chore; slug lowercase words joined by hyphens, at most 5."""

import re
import sys

NAME = re.compile(r"^(feat|fix|chore)/[a-z0-9]+(-[a-z0-9]+){0,4}$")

name = sys.argv[1] if len(sys.argv) > 1 else ""
if NAME.match(name):
    print("OK")
else:
    print(f"BAD: {name!r} isn't <feat|fix|chore>/<slug of at most 5 lowercase words>")
    sys.exit(1)
