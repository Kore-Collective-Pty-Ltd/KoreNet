"""Measure which KRPT triggers actually have a concrete handler declaring their identity.

A passing test suite does not mean a trigger is implemented: the conformance suite is
satisfied when an unimplemented trigger refuses explicitly. This reports the difference.
"""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config" / "krpt" / "canonical-trigger-catalog.json"
INDEX = pathlib.Path(r"C:\code\exports\KRPT-PROMPT-INDEX.json")
SKIP_DIRS = {"bin", "obj", "TestResults", "node_modules", ".git", ".tmp"}

ID_DECL = re.compile(r'\bconst\s+string\s+Id\s*=\s*"([^"]+)"')


def declared_ids() -> dict[str, str]:
    """Trigger id -> declaring file. Scans every tracked AND untracked .cs file: handlers also
    live outside the KoreNet.* projects (KrptSystemEmergencyStopAdapter is in KoreOps.PNR.Module),
    and a fixed source-root list silently under-reports coverage. `git ls-files` rather than
    rglob — a full walk of this repo takes minutes. `--others` is essential: without it newly
    written, not-yet-committed handlers are invisible and coverage reads far too low."""
    listing = subprocess.run(
        [
            "git",
            "-C",
            str(ROOT),
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "*.cs",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()

    found: dict[str, str] = {}
    for rel in listing:
        parts = pathlib.PurePosixPath(rel).parts
        if any(p in SKIP_DIRS for p in parts) or "Tests" in rel:
            continue
        try:
            text = (ROOT / rel).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for trigger in ID_DECL.findall(text):
            found.setdefault(trigger, rel)
    return found


def main() -> int:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    triggers = [t["id"] for dom in catalog["domains"] for t in dom["triggers"]]
    declared = declared_ids()
    implemented = {t: declared[t] for t in triggers if t in declared}

    print(f"catalog triggers   : {len(triggers)}")
    print(f"with a handler Id  : {len(implemented)}")
    print(f"unimplemented      : {len(triggers) - len(implemented)}")

    outside = {
        t: f
        for t, f in implemented.items()
        if not f.startswith(("KoreNet.Common", "KoreNet.API", "KoreReconcile.Core"))
    }
    if outside:
        print(f"\nhandlers outside the KoreNet.* projects ({len(outside)}):")
        for trigger, file in sorted(outside.items()):
            print(f"  {trigger}  <-  {file}")

    if INDEX.exists():
        order = [
            p["triggerId"]
            for p in json.loads(INDEX.read_text(encoding="utf-8"))["prompts"]
        ]
        for label, lo, hi in (("batch 1 (1-20)", 0, 20), ("batch 2 (21-43)", 20, 43)):
            window = order[lo:hi]
            missing = [t for t in window if t not in implemented]
            print(f"\n{label}: {len(window) - len(missing)}/{len(window)} implemented")
            for trigger in missing:
                print(f"  NOT IMPLEMENTED: {trigger}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
