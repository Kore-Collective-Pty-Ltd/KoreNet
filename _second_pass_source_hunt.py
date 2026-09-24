"""Second-pass source hunt for the 23 'no source' spoofers.

The first mapper only matched *.csproj, so Node/React/Python services would be missed.
Widen to package.json, Dockerfile, pyproject/requirements, and any directory whose name
matches the service.
"""
import json
import pathlib
import re
import subprocess

root = pathlib.Path(r"C:\Code\kn-catB")
tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True,
                         text=True).stdout.splitlines()

sm = json.load(open(r"C:\Code\korenetnew\_spoof_source_map.json", encoding="utf-8"))
names = [r["name"] for r in sm["noSource"]]

MARKERS = ("package.json", "Dockerfile", "pyproject.toml", "requirements.txt",
           "go.mod", "index.html", "vite.config.ts", "next.config.js")


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def variants(n):
    out = {n, n.replace("-", ""), n.replace("-", ".")}
    for p in ("korenet-", "kore-"):
        if n.startswith(p):
            out.add(n[len(p):])
            out.add(n[len(p):].replace("-", ""))
    return {norm(v) for v in out if v}


results = []
for n in names:
    keys = variants(n)
    hits = []
    for t in tracked:
        parts = [norm(x) for x in pathlib.Path(t).parts]
        if not any(k in parts for k in keys):
            continue
        if pathlib.Path(t).name in MARKERS or t.endswith((".csproj", ".tsx", ".jsx")):
            hits.append(t)
    # de-dup to the shallowest few
    hits = sorted(set(hits), key=lambda p: (p.count("/"), p))[:5]
    results.append({"name": n, "hits": hits})

has = [r for r in results if r["hits"]]
none = [r for r in results if not r["hits"]]

print(f"=== 'no source' services that DO have non-.NET source — {len(has)} ===")
for r in has:
    print(f"  {r['name']}")
    for h in r["hits"]:
        print(f"      {h}")

print(f"\n=== genuinely NO source anywhere — {len(none)} ===")
for r in none:
    print(f"  {r['name']}")

json.dump({"hasOtherSource": has, "trulyNone": none},
          open(r"C:\Code\korenetnew\_nosource_secondpass.json", "w", encoding="utf-8"),
          indent=2)
print(f"\nwrote _nosource_secondpass.json")
