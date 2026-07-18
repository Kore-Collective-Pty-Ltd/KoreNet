#!/usr/bin/env python3
"""Inspect the malformed literal-\\n Apex Elite injection region in portal app.py files."""
import os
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

for p in MAL:
    ap = os.path.join(SERVICES, p, "app.py")
    with open(ap, "r", encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    # find all literal backslash-n occurrences (2 chars: 0x5C 0x6E)
    idxs = [m.start() for m in re.finditer(r"\\n", text)]
    # classify: is the literal \n immediately preceded by a real newline (line-leading)?
    line_leading = 0
    in_string_risk = 0
    contexts = []
    for i in idxs:
        prev = text[i-1] if i > 0 else "\n"
        after = text[i+2:i+10]
        if prev in "\r\n":
            line_leading += 1
            contexts.append(after.replace("\n","<NL>")[:8])
        else:
            in_string_risk += 1
    print(f"{p:<22} total_literal_backslash_n={len(idxs):<3} line_leading={line_leading} instring={in_string_risk} ctx={contexts[:3]}")
