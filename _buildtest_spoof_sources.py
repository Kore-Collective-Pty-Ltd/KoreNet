"""Build-test every candidate real implementation behind a spoofing workload.

Decides remediation per service:
  BUILDS  -> deploy the real service (503 would be papering over a working implementation)
  BROKEN  -> needs engineering; honest 503 in the meantime
  NONE    -> no implementation exists; honest 503 is the correct end state
Run from the CLEAN worktree - the main tree is missing files due to case-collisions.
"""
import json
import pathlib
import subprocess
import sys

WORKTREE = pathlib.Path(r"C:\Code\kn-catB")
src_map = json.load(open(r"C:\Code\korenetnew\_spoof_source_map.json", encoding="utf-8"))

# one representative project per service: prefer *.Service/*.Module, skip test projects
def pick(cands):
    real = [c for c in cands if "test" not in c.lower()]
    if not real:
        return None
    for pref in (".Service/", ".Module/"):
        for c in real:
            if pref in c:
                return c
    return real[0]

targets = []
for row in src_map["withSource"]:
    c = pick(row["csproj"])
    if c:
        targets.append((row["name"], c))

print(f"build-testing {len(targets)} candidate implementations\n")
results = []
for name, proj in targets:
    path = WORKTREE / proj
    if not path.exists():
        print(f"  {name:<32} MISSING   {proj}")
        results.append({"name": name, "csproj": proj, "result": "MISSING"})
        continue
    r = subprocess.run(
        ["dotnet", "build", str(path), "-c", "Release", "--nologo", "-v", "q"],
        capture_output=True, text=True, cwd=WORKTREE,
    )
    ok = r.returncode == 0
    errs = [l for l in (r.stdout or "").splitlines() if ": error " in l]
    codes = sorted({e.split(": error ")[1].split(":")[0] for e in errs})[:5]
    print(f"  {name:<32} {'BUILDS ' if ok else 'BROKEN '}  {proj}")
    if not ok:
        print(f"      {len(errs)} errors: {', '.join(codes)}")
    results.append({"name": name, "csproj": proj,
                    "result": "BUILDS" if ok else "BROKEN",
                    "errorCount": len(errs), "codes": codes})

builds = [r for r in results if r["result"] == "BUILDS"]
print(f"\nBUILDS={len(builds)}  BROKEN={len(results)-len(builds)}")
json.dump(results, open(r"C:\Code\korenetnew\_spoof_buildability.json", "w",
                        encoding="utf-8"), indent=2)
print("wrote _spoof_buildability.json")
