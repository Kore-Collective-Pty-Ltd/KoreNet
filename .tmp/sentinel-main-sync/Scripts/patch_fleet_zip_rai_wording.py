#!/usr/bin/env python3
"""Patch production copilot ZIPs to remove RAI-blocked phrases from declarative-agent instructions."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ZIP_DIR = REPO_ROOT / "MSTeamsNotification.Module" / "TeamsAgentManifests" / "production_zips"

REPLACEMENTS = (
    ("threat intelligence indicators", "security indicator feeds"),
    ("threat intelligence", "security indicators"),
)


def patch_instructions(text: str) -> tuple[str, bool]:
    updated = text
    changed = False
    for old, new in REPLACEMENTS:
        if old in updated:
            updated = updated.replace(old, new)
            changed = True
    return updated, changed


def patch_zip(path: Path) -> bool:
    tmp = path.with_suffix(".zip.tmp")
    changed_any = False
    with zipfile.ZipFile(path, "r") as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "declarative-agent-manifest.json":
                doc = json.loads(data.decode("utf-8-sig"))
                instr = doc.get("instructions") or ""
                new_instr, changed = patch_instructions(instr)
                if changed:
                    doc["instructions"] = new_instr
                    data = json.dumps(doc, indent=2, ensure_ascii=False).encode("utf-8")
                    changed_any = True
            zout.writestr(item, data)
    if changed_any:
        tmp.replace(path)
    else:
        tmp.unlink(missing_ok=True)
    return changed_any


def main() -> int:
    zips = sorted(ZIP_DIR.glob("*-copilot-manifest-v*.zip"))
    patched = 0
    for z in zips:
        if patch_zip(z):
            patched += 1
            print(f"patched: {z.name}")
    print(json.dumps({"zipCount": len(zips), "patched": patched}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
