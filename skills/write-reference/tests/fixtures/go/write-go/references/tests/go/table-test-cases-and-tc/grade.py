"""Grade a use task: is the table test named `cases`, looped as `tc`, each case run with t.Run(tc.name, ...)? Usage: grade.py <work folder>"""
import re
import sys

try:
    src = open(sys.argv[1] + "/add_test.go", encoding="utf-8").read()
except OSError:
    src = ""
fails = []
if not re.search(r"\bcases\s*:?=\s*\[\]", src):
    fails.append("the slice isn't named cases")
if not re.search(r"for\s+_,\s*tc\s*:?=\s*range\s+cases\b", src):
    fails.append("the loop variable isn't tc over cases")
if not re.search(r"t\.Run\(\s*tc\.name\b", src):
    fails.append("no case runs with t.Run(tc.name, ...)")
for f in fails:
    print("FAIL " + f)
print(f"FAILS: {len(fails)}")
