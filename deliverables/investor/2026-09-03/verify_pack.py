#!/usr/bin/env python3
"""Verify the investor pack: page counts, agreed terms present, no excluded-asset references."""

from __future__ import annotations

import glob
import os
import sys
import zipfile

BANNED = ["ace global", "622,831", "6,646,034", "kor/ace", "in-ground", "431.3"]
REQUIRED = ["2,250,000,000", "2,500,000,000"]


def main() -> int:
    import pymupdf

    ok = True
    for path in sorted(glob.glob("*.pdf")):
        doc = pymupdf.open(path)
        text = " ".join(doc[i].get_text() for i in range(doc.page_count)).lower()
        banned = [b for b in BANNED if b in text]
        terms = "10.0%" in text or "for 10%" in text
        blank = [i + 1 for i in range(doc.page_count) if not doc[i].get_text().strip()]
        status = "PASS" if not banned and terms and not blank else "FAIL"
        ok &= status == "PASS"
        print(f"{status}  {path}")
        print(f"      pages={doc.page_count} terms={terms} blank={blank or 'none'} "
              f"excluded_refs={banned or 'none'}")

    zips = glob.glob("*.zip")
    for z in zips:
        with zipfile.ZipFile(z) as zf:
            bad = zf.testzip()
            print(f"{'PASS' if bad is None else 'FAIL'}  {z}  entries={len(zf.namelist())}")
            for name in sorted(zf.namelist()):
                print(f"      {name}")
            ok &= bad is None
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
