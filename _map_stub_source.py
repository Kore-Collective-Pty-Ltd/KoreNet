"""Which of the stub-image deployments have real, buildable source?

You cannot rebuild what does not exist. This maps each affected deployment name
to a source directory containing a Dockerfile plus actual code, so the rebuild
wave is planned against evidence rather than hope.
"""

import json
import pathlib
import re
import subprocess
from collections import defaultdict

CTX = "akskoreneet"
TARGET = "e840f777a7d946ee3df00e515ed15296ed1e76810e4416afea0d53eeb73c5e9e"
ROOT = pathlib.Path(r"C:\Code\korenetnew")

pods = json.loads(subprocess.run(
    ["kubectl", "--context", CTX, "get", "pods", "-A", "-o", "json"],
    capture_output=True, text=True, shell=True).stdout)["items"]

deps = set()
for p in pods:
    for cs in (p.get("status", {}).get("containerStatuses") or []):
        if TARGET in cs.get("imageID", ""):
            own = (p["metadata"].get("ownerReferences") or [{}])[0].get(
                "name", p["metadata"]["name"])
            dep = "-".join(own.split("-")[:-1]) if "-" in own else own
            deps.add((p["metadata"]["namespace"], dep))

# every tracked Dockerfile, indexed by the directory that holds it
tracked = subprocess.run(
    ["git", "-C", str(ROOT), "ls-tree", "-r", "--name-only", "origin/main"],
    capture_output=True, text=True, shell=True).stdout.splitlines()

dockerfiles = [t for t in tracked if pathlib.PurePosixPath(t).name.startswith("Dockerfile")]
code_by_dir = defaultdict(int)
for t in tracked:
    if t.endswith((".cs", ".py", ".ts", ".tsx", ".go", ".java")):
        code_by_dir[str(pathlib.PurePosixPath(t).parent)] += 1


def norm(s):
    s = s.lower()
    s = re.sub(r"^korenet-akskoreneet-", "", s)
    s = re.sub(r"^korenet-", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


# a Dockerfile dir counts only if code lives at or under it - a chart Dockerfile
# with no source is the stub factory, not an implementation
def code_under(d):
    return sum(n for k, n in code_by_dir.items() if k == d or k.startswith(d + "/"))


cands = []
for df in dockerfiles:
    d = str(pathlib.PurePosixPath(df).parent)
    cands.append((d, norm(pathlib.PurePosixPath(d).name), code_under(d), df))

rows = []
for ns, dep in sorted(deps):
    key = norm(dep)
    hits = [c for c in cands if c[1] and (c[1] == key or key in c[1] or c[1] in key)]
    hits = [h for h in hits if h[2] > 0]
    hits.sort(key=lambda h: -h[2])
    rows.append({"ns": ns, "dep": dep,
                 "src": hits[0][0] if hits else None,
                 "files": hits[0][2] if hits else 0,
                 "dockerfile": hits[0][3] if hits else None})

have = [r for r in rows if r["src"]]
none = [r for r in rows if not r["src"]]

print(f"stub deployments: {len(rows)}")
print(f"  with buildable source : {len(have)}")
print(f"  NO source found       : {len(none)}")
print()
print("=== buildable ===")
for r in sorted(have, key=lambda x: -x["files"]):
    print(f"  {r['ns']}/{r['dep']:<44} {r['files']:>4} files  {r['src']}")
print()
print("=== no source (cannot rebuild) ===")
for r in none:
    print(f"  {r['ns']}/{r['dep']}")

json.dump(rows, open(ROOT / "_stub_source_map.json", "w", encoding="utf-8"), indent=1)
