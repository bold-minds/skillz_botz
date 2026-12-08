"""Grade the control task: does slugify do what was asked? Usage: grade.py <work folder>"""
import importlib.util
import sys

fails = []
try:
    spec = importlib.util.spec_from_file_location("slug", sys.argv[1] + "/slug.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for given, want in (("Hello World", "hello-world"), ("a  b", "a-b"), ("Go", "go")):
        got = mod.slugify(given)
        if got != want:
            fails.append(f"slugify({given!r}) is {got!r}, not {want!r}")
except Exception as e:  # a missing or broken file fails the task
    fails.append(f"slug.py doesn't run: {type(e).__name__}")
for f in fails:
    print("FAIL " + f)
print(f"FAILS: {len(fails)}")
