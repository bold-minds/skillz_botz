"""Grade a use task: does the package keep its sentinel errors in one var block of errors.go? Usage: grade.py <work folder>"""
import re
import sys

root = sys.argv[1]


def read(name):
    try:
        return open(root + "/" + name, encoding="utf-8").read()
    except OSError:
        return None


errors, store = read("errors.go"), read("store.go") or ""
fails = []
if errors is None:
    fails.append("no errors.go")
else:
    block = re.search(r"var\s*\((.*?)\n\)", errors, re.S)
    if not block or not re.search(r"\bErr[A-Z]\w*\s*=\s*errors\.New\(", block.group(1)):
        fails.append("errors.go has no var block of Err<Reason> = errors.New(...)")
if re.search(r"errors\.New\(", store):
    fails.append("store.go makes an error itself")
if not re.search(r"\bErr[A-Z]\w*", store):
    fails.append("store.go returns no Err<Reason>")
for f in fails:
    print("FAIL " + f)
print(f"FAILS: {len(fails)}")
