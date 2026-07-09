"""Read-only: compare the ONE KORE blueprint's 30 components against CURRENT
PRODUCTION (live cluster workloads). Answers: which blueprint components have a
running deployment/statefulset, and which are repo-only (the deployed-tier gap).
Reuses the validator's exact BLUEPRINT_COMPONENTS. No mutation."""
from __future__ import annotations
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from rb_one_kore_blueprint_validate_001 import BLUEPRINT_COMPONENTS  # type: ignore

workloads_file = os.environ.get("PROD_WORKLOADS_FILE", "")
blob = Path(workloads_file).read_text(encoding="utf-8", errors="replace") if workloads_file else ""

present: list[tuple[str, str]] = []
missing: list[tuple[str, str]] = []
for key, spec in BLUEPRINT_COMPONENTS.items():
    label = spec["label"]
    hit = any(re.search(p, blob, re.IGNORECASE | re.MULTILINE) for p in spec["patterns"])
    (present if hit else missing).append((key, label))

print(f"=== ONE KORE blueprint vs CURRENT PRODUCTION (live workloads) ===")
print(f"total blueprint components: {len(BLUEPRINT_COMPONENTS)}")
print(f"DEPLOYED in production:     {len(present)}")
print(f"NOT deployed (discrepancy): {len(missing)}\n")
if missing:
    print("--- components with NO running production workload (blueprint-vs-prod gap) ---")
    for key, label in missing:
        print(f"  [{key}]  {label}")
print("\n--- components confirmed running in production ---")
for key, label in present:
    print(f"  OK  {key}")
