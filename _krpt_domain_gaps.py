"""Per-domain KRPT coverage: which domains are wholly unimplemented, and how large."""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "Scripts"))
import json
import subprocess
import re

ROOT = pathlib.Path(__file__).resolve().parent
CATALOG = ROOT / "config" / "krpt" / "canonical-trigger-catalog.json"
SKIP_DIRS = {"bin", "obj", "TestResults", "node_modules", ".git", ".tmp"}
ID_DECL = re.compile(r'\bconst\s+string\s+Id\s*=\s*"([^"]+)"')

listing = subprocess.run(
    ["git", "-C", str(ROOT), "ls-files", "--cached", "--others", "--exclude-standard", "*.cs"],
    capture_output=True, text=True, check=True,
).stdout.splitlines()

declared: set[str] = set()
for rel in listing:
    parts = pathlib.PurePosixPath(rel).parts
    if any(p in SKIP_DIRS for p in parts) or "Tests" in rel:
        continue
    try:
        text = (ROOT / rel).read_text(encoding="utf-8", errors="ignore")
    except OSError:
        continue
    declared.update(ID_DECL.findall(text))

catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
rows = []
for dom in catalog["domains"]:
    ids = [t["id"] for t in dom["triggers"]]
    missing = [i for i in ids if i not in declared]
    rows.append((len(missing), len(ids), dom.get("name") or dom.get("domain") or dom.get("id")))

rows.sort(key=lambda r: (-r[0], r[2]))
print("untouched domains (every trigger missing), largest first:")
for missing, total, name in rows:
    if missing and missing == total:
        print(f"  {name:<28} {missing}/{total}")
print("\npartially implemented:")
for missing, total, name in rows:
    if missing and missing != total:
        print(f"  {name:<28} {missing}/{total} missing")
