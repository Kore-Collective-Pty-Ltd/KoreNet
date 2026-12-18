"""Map each spoofing workload to candidate real source in the repo.

Prevents 503-ing a service that actually has a working implementation waiting to be built
(as was the case for kore-jpm-callback-unifier, which compiles clean).
"""
import json
import pathlib
import re
import subprocess

root = pathlib.Path(__file__).resolve().parent
tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True,
                         text=True).stdout.splitlines()
csprojs = [p for p in tracked if p.endswith(".csproj")]
pyproj = [p for p in tracked if p.endswith(("Program.cs", "main.py", "app.py", "index.ts"))]

audit = json.load(open(root / "_spoof_reaudit.json", encoding="utf-8"))
names = sorted({r["name"] for r in audit["pure"]})


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def strip_prefix(n):
    for p in ("korenet-akskoreneet-", "korenet-", "kore-"):
        if n.startswith(p):
            return n[len(p):]
    return n


rows = []
for n in names:
    keys = {norm(n), norm(strip_prefix(n)), norm(n.replace("-", ""))}
    hits = []
    for c in csprojs:
        stem = norm(pathlib.Path(c).stem)
        parent = norm(pathlib.Path(c).parent.name)
        if stem in keys or parent in keys or any(k and k in stem for k in keys):
            hits.append(c)
    entry = {"name": n, "csproj": sorted(set(hits))[:4]}
    rows.append(entry)

have = [r for r in rows if r["csproj"]]
none = [r for r in rows if not r["csproj"]]

print(f"=== SPOOFERS WITH CANDIDATE REAL SOURCE — {len(have)} ===")
for r in have:
    print(f"  {r['name']}")
    for c in r["csproj"]:
        print(f"      {c}")

print(f"\n=== SPOOFERS WITH NO MATCHING PROJECT — {len(none)} ===")
print("  " + ", ".join(r["name"] for r in none))

json.dump({"withSource": have, "noSource": none},
          open(root / "_spoof_source_map.json", "w", encoding="utf-8"), indent=2)
print(f"\ntotal={len(rows)}  wrote _spoof_source_map.json")
