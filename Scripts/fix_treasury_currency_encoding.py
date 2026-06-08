#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fix remaining mojibake in treasury-dashboard templates."""

from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "services/treasury-dashboard/app.py"

text = TARGET.read_text(encoding="utf-8")
REPLACEMENTS = {
    "\u00e2\u201a\u00ac": "\u20ac",  # €
    "\u00e2\u20ac\u201d": "\u2014",  # —
}
for old, new in REPLACEMENTS.items():
    text = text.replace(old, new)
TARGET.write_text(text, encoding="utf-8")
print("remaining euro-mojibake", text.count("\u00e2\u201a\u00ac"))
print("remaining emdash-mojibake", text.count("\u00e2\u20ac\u201d"))
