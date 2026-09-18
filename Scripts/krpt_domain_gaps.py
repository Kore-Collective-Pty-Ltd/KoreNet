"""Group the unimplemented KRPT triggers by catalog domain.

The coverage report answers "how many", which is the wrong question when choosing what to
build next. This answers "which domain, and is anybody already in it" - a domain whose files
already exist on disk belongs to another session, committed or not, and claiming it a second
time produces two handlers for one trigger and a fail-closed startup.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config" / "krpt" / "canonical-trigger-catalog.json"
SKIP_DIRS = {"bin", "obj", "TestResults", "node_modules", ".git", ".tmp"}
ID_DECL = re.compile(r'\bconst\s+string\s+Id\s*=\s*"([^"]+)"')


def declared_ids() -> set[str]:
    listing = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "--cached", "--others", "--exclude-standard", "*.cs"],
        capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    found: set[str] = set()
    for rel in listing:
        if any(p in SKIP_DIRS for p in pathlib.PurePosixPath(rel).parts) or "Tests" in rel:
            continue
        try:
            text = (ROOT / rel).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        found.update(ID_DECL.findall(text))
    return found


def main() -> int:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    declared = declared_ids()

    rows = []
    for dom in catalog["domains"]:
        missing = [t["id"] for t in dom["triggers"] if t["id"] not in declared]
        if not missing:
            continue
        # A file bearing the family name means somebody is already in this domain, whether or
        # not their handlers declare ids yet. Untracked counts: they are still a collision.
        stem = "".join(p.capitalize() for p in re.split(r"[^A-Za-z0-9]+", dom["domain"]) if p)
        claimed = sorted(p.name for p in (ROOT / "KoreNet.Common" / "Krpt").glob(f"Krpt{stem}*.cs"))
        rows.append((len(missing), dom["domain"], len(dom["triggers"]), claimed))

    rows.sort(key=lambda r: (-r[0], r[1]))
    print(f"{'missing':>7}  {'of':>3}  domain")
    for missing, domain, total, claimed in rows:
        flag = f"   <-- ALREADY ON DISK: {', '.join(claimed)}" if claimed else ""
        print(f"{missing:>7}  {total:>3}  {domain}{flag}")
    print(f"\ndomains with a gap : {len(rows)}")
    print(f"triggers missing   : {sum(r[0] for r in rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
