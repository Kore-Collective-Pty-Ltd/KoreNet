#!/usr/bin/env python3
"""Verify build manifests of named critical-path deployable components.

Companion check for the critical-path coverage gate. Each argument is a
component directory (relative to the repo root). For each one this verifies
the manifest layer a running artifact is built from still exists and parses:

* ``package.json`` — valid JSON with a ``name``
* ``tsconfig.json`` — valid JSON (when present)
* ``Dockerfile`` — present and non-empty
* a source tree (``src/`` or any ``*.py``/``*.ts``/``*.cs`` at the root)

A deployable component referenced by no CI workflow can diverge from the
artifact actually running with nothing detecting it — this step is the CI
reference for the money/authorization-path MCP servers it names. Read-only:
it builds nothing, deploys nothing, moves no value.

Usage:
    python Scripts/verify_critical_path_deployables.py Tools/mcp-ledger-server ...
Exit code 1 on the first structural defect found per component (all defects
reported, run completes so the full list prints).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def verify(component: Path) -> list[str]:
    defects: list[str] = []
    if not component.is_dir():
        return [f"{component}: directory missing"]

    pkg = component / "package.json"
    if pkg.is_file():
        try:
            manifest = json.loads(pkg.read_text(encoding="utf-8"))
            if not manifest.get("name"):
                defects.append(f"{component}: package.json has no 'name'")
        except (OSError, json.JSONDecodeError) as exc:
            defects.append(f"{component}: package.json unreadable — {exc}")

    tsconfig = component / "tsconfig.json"
    if tsconfig.is_file():
        try:
            json.loads(tsconfig.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            defects.append(f"{component}: tsconfig.json unreadable — {exc}")

    dockerfile = component / "Dockerfile"
    if not dockerfile.is_file() or dockerfile.stat().st_size == 0:
        defects.append(f"{component}: Dockerfile missing or empty")

    src_dir = component / "src"
    has_source = src_dir.is_dir() and any(src_dir.iterdir())
    has_root_source = (
        any(component.glob("*.py"))
        or any(component.glob("*.ts"))
        or any(component.glob("*.cs"))
    )
    if not has_source and not has_root_source:
        defects.append(f"{component}: no source tree (src/ or root sources)")

    return defects


def main(argv: list[str]) -> int:
    components = argv[1:]
    if not components:
        print("no components specified", file=sys.stderr)
        return 2

    all_defects: list[str] = []
    for rel in components:
        defects = verify(REPO / rel)
        all_defects.extend(defects)
        status = "FAIL" if defects else "ok"
        print(f"{status:4} {rel}")
        for defect in defects:
            print(f"     {defect}")

    if all_defects:
        print(
            f"\n{len(all_defects)} manifest defect(s) across {len(components)} components"
        )
        return 1
    print(f"\n{len(components)} critical-path components verified")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
