#!/usr/bin/env python3
"""Remove orphaned kwargs lines left after upgrade_fastapi_endpoints_live.py."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FASTAPI_DIR = ROOT / "api" / "fastapi"

RETURN_RE = re.compile(r"^\s+return _live(_post)?\([^)]*\)\s*$")
ORPHAN_RE = re.compile(r"^\s+(\w+\s*=|\)|modules=|targets=|broadcastId=|routerModules=)")


def fix_file(path: Path) -> bool:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out: list[str] = []
    changed = False
    i = 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        if RETURN_RE.match(line):
            i += 1
            while i < len(lines) and ORPHAN_RE.match(lines[i]):
                changed = True
                i += 1
            continue
        i += 1
    if not changed:
        return False
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"Fixed {path.name}")
    return True


def main() -> int:
    count = 0
    for path in sorted(FASTAPI_DIR.glob("*_endpoints.py")):
        if fix_file(path):
            count += 1
    print(f"Fixed {count} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
