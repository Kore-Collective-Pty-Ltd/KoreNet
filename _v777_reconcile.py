"""Reconcile the v777 retag batch: for each single-digest repo, verify a :777
tag exists in ACR and points at the expected (currently-running) digest.

Read-only. Emits missing/mismatched so they can be re-imported.
"""
import json
import subprocess
import sys

PLAN = sys.argv[1]
OUT = sys.argv[2]
ACR = "korenetsacr"
REG = f"{ACR}.azurecr.io"

plan = json.load(open(PLAN, encoding="utf-8"))
targets = []
for rec in plan["retag"] + plan["hold_gated"]:
    targets.append((rec["repo"], rec["liveDigests"][0]["digest"]))

ok = missing = mismatch = 0
missing_list, mismatch_list = [], []
for i, (repo, want) in enumerate(targets, 1):
    r = subprocess.run(
        ["az.cmd", "acr", "manifest", "show-metadata", f"{REG}/{repo}:777",
         "--query", "digest", "-o", "tsv", "--only-show-errors"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    got = (r.stdout or "").strip()
    if r.returncode != 0 or not got.startswith("sha256:"):
        missing += 1
        missing_list.append((repo, want))
    elif got != want:
        mismatch += 1
        mismatch_list.append((repo, want, got))
    else:
        ok += 1
    if i % 50 == 0:
        print(f"  [{i}/{len(targets)}] ok={ok} missing={missing} mismatch={mismatch}", flush=True)

print(f"\nRECONCILE: ok={ok} missing={missing} mismatch={mismatch} / {len(targets)}", flush=True)
json.dump(
    {"ok": ok, "missing": missing_list, "mismatch": mismatch_list},
    open(OUT, "w", encoding="utf-8"), indent=2,
)
print(f"detail -> {OUT}", flush=True)
