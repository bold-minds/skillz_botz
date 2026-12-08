"""Grade a use task: is every error `LoadPort` wraps prefixed with its name? Usage: grade.py <work folder>"""
import re
import sys

try:
    src = open(sys.argv[1] + "/load.go", encoding="utf-8").read()
except OSError:
    src = ""
fails = []
wraps = re.findall(r'fmt\.Errorf\(\s*"([^"]*)"', src)
if not any("%w" in w for w in wraps):
    fails.append("no error is wrapped with %w")
for w in wraps:
    if "%w" in w and not w.startswith("LoadPort: "):
        fails.append(f"a wrapped error starts {w[:20]!r}, not with the function's name")
if re.search(r"return\s+[^\n]*,\s*err\s*$", src, re.M):
    fails.append("an error is returned bare")
for f in fails:
    print("FAIL " + f)
print(f"FAILS: {len(fails)}")
