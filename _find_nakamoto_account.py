"""Locate the Bryan Maiden treasury account at Wells Fargo, and any 'Nakamoto' owner.

Wells Fargo is said to hold 'General Benjii Nakamoto' as the account owner. That
name needs checking against what our own records say before any certificate is
drafted - an account owner name is the single field a bank will not accept a
correction on without documentary proof.
"""

import json
import os
import re

ROOT = r"c:\Code\korenetnew"
SKIP = {".git", "node_modules", "bin", "obj", "__pycache__", ".venv", "venv", "dist"}
MAX = 8_000_000

nakamoto = re.compile(r"nakamoto", re.I)
wf_acct = re.compile(r'"([^"]*account[^"]*)"\s*:\s*"?([0-9]{8,20})"?', re.I)

nak_hits = {}
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in SKIP]
    for fn in filenames:
        if os.path.splitext(fn)[1].lower() not in (".json", ".txt", ".md", ".csv"):
            continue
        p = os.path.join(dirpath, fn)
        try:
            if os.path.getsize(p) > MAX:
                continue
            with open(p, "r", encoding="utf-8", errors="ignore") as fh:
                text = fh.read()
        except OSError:
            continue
        if nakamoto.search(text):
            # capture the lines mentioning nakamoto, with any nearby account no.
            for line in text.splitlines():
                if nakamoto.search(line):
                    nak_hits.setdefault(os.path.relpath(p, ROOT), []).append(
                        line.strip()[:200]
                    )

print(f"FILES MENTIONING 'NAKAMOTO': {len(nak_hits)}")
for p in sorted(nak_hits)[:15]:
    print(f"\n{p}  ({len(nak_hits[p])} lines)")
    for line in nak_hits[p][:5]:
        print(f"   {line}")
