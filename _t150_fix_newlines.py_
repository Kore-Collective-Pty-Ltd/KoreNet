import os
import re
import subprocess
import sys

WT = os.environ["KN_T150_WT"]
FILES = [
    "services/governance-dashboard/app.py",
    "services/sentinel-dashboard/app.py",
    "services/benjii-dashboard/app.py",
    "services/verification-portal/app.py",
    "services/customer-portal/app.py",
    "services/aile-dashboard/app.py",
]

for rel in FILES:
    path = os.path.join(WT, rel)
    with open(path, "r", encoding="utf-8", newline="") as fh:
        content = fh.read()
    # Fix systemic pre-existing bug: lines that literally start with the two
    # characters backslash-n (a mangled newline) instead of a real line break.
    fixed = re.sub(r"(?m)^\\n", "", content)
    if fixed != content:
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(fixed)
        print(f"FIXED literal-\\n {rel}")
    else:
        print(f"no change  {rel}")

print("--- recompile ---")
bad = 0
for rel in FILES:
    r = subprocess.run([sys.executable, "-m", "py_compile", os.path.join(WT, rel)], capture_output=True, text=True)
    if r.returncode == 0:
        print(f"OK   {rel}")
    else:
        bad += 1
        print(f"FAIL {rel}: {r.stderr.strip().splitlines()[-1] if r.stderr else '?'}")
sys.exit(1 if bad else 0)
