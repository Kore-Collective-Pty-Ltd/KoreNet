#!/usr/bin/env python3
"""Fix the malformed literal-\\n Apex Elite injection in portal app.py files.

The injection wrote a line-leading literal backslash-n (2 chars) where a real
newline belonged, producing `SyntaxError: unexpected character after line
continuation character`. This removes ONLY line-leading literal `\\n`
(a real newline immediately followed by the 2-char sequence backslash+n),
leaving any in-string `\\n` untouched.
"""
from __future__ import annotations

import os
import py_compile
import re
import sys

WT = sys.argv[1]
SERVICES = os.path.join(WT, "services")
MAL = [
    "african-ai-engine","auth-dashboard","compliance-dashboard","dex-dashboard",
    "ecostress-lab","elite-bank","escrow-webhook","exchange-dashboard","gbcc-dashboard",
    "irr-dashboard","kip-dashboard","ledger-dashboard","lick-dashboard","morrisonbank",
    "onboarding-portal","overdraft-dashboard","settlements-dashboard","swift-dashboard",
    "treasury-dashboard","vault-dashboard","wise-portal",
]

# real newline (LF or CRLF) followed by a line-leading literal backslash-n
PAT = re.compile(r"(\r?\n)\\n")

ok, failed = [], []
for p in MAL:
    ap = os.path.join(SERVICES, p, "app.py")
    with open(ap, "r", encoding="utf-8", newline="") as fh:
        text = fh.read()
    fixed, n = PAT.subn(r"\1", text)
    if n == 0:
        failed.append(f"{p}: no line-leading literal \\n found")
        continue
    with open(ap, "w", encoding="utf-8", newline="") as fh:
        fh.write(fixed)
    try:
        py_compile.compile(ap, doraise=True)
        ok.append(f"{p}: fixed {n} occurrence(s), py_compile OK")
    except py_compile.PyCompileError as e:
        failed.append(f"{p}: STILL BROKEN -> {str(e).splitlines()[-1][:80]}")

print("=== FIXED + COMPILE OK ===")
for r in ok:
    print("  " + r)
if failed:
    print("=== ATTENTION ===")
    for r in failed:
        print("  " + r)
print(f"\n{len(ok)}/{len(MAL)} fixed & compiling")
