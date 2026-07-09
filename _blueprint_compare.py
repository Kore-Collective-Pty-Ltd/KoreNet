"""Read-only: score two git refs against the ONE KORE blueprint's 30 components.
Reuses the validator's exact BLUEPRINT_COMPONENTS definitions; matches each
component's patterns against the ref's tracked file paths (the 'defined' tier).
No mutation; no checkout."""
from __future__ import annotations
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from rb_one_kore_blueprint_validate_001 import BLUEPRINT_COMPONENTS  # type: ignore

REFS = ["origin/main", "origin/recovery/api-master-sovereign"]


def tracked_paths(ref: str) -> str:
    out = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", ref],
        capture_output=True, text=True, errors="replace",
    )
    return out.stdout


def score(ref: str) -> tuple[int, list[str]]:
    blob = tracked_paths(ref)
    missing: list[str] = []
    ok = 0
    for key, spec in BLUEPRINT_COMPONENTS.items():
        pats = spec["patterns"]
        hit = any(re.search(p, blob, re.IGNORECASE | re.MULTILINE) for p in pats)
        if hit:
            ok += 1
        else:
            missing.append(key)
    return ok, missing


results = {}
for ref in REFS:
    ok, missing = score(ref)
    results[ref] = (ok, missing)
    print(f"{ref:45s}  {ok}/{len(BLUEPRINT_COMPONENTS)} components present")
    if missing:
        print(f"    MISSING: {', '.join(missing)}")

# Which components does ONLY ONE ref have (the differentiator)?
m_main = set(results["origin/main"][1])
m_rec = set(results["origin/recovery/api-master-sovereign"][1])
only_missing_in_main = m_main - m_rec
only_missing_in_rec = m_rec - m_main
print("\n=== differentiators ===")
print(f"  components main LACKS but recovery HAS: {sorted(only_missing_in_main) or 'none'}")
print(f"  components recovery LACKS but main HAS: {sorted(only_missing_in_rec) or 'none'}")
