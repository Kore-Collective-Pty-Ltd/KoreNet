"""Batch A safety check: for each ingress in the delete set, confirm NONE of its
host/path backends is a healthy (non-ExternalName, eps>0) service. Any ingress
that routes even one host to a healthy backend is EXCLUDED (printed as UNSAFE).
"""
from __future__ import annotations
import json, os, sys
D = os.path.join(os.environ.get("TEMP", "/tmp"), "korenet_audit")
def load(n):
    with open(os.path.join(D, n), encoding="utf-8") as f: return json.load(f)
ingress = load("ingress.json")["items"]
svc = {(s["metadata"]["namespace"], s["metadata"]["name"]): s for s in load("svc.json")["items"]}
ep = {}
for e in load("endpoints.json")["items"]:
    m = e["metadata"]; ep[(m["namespace"], m["name"])] = sum(len(ss.get("addresses") or []) for ss in (e.get("subsets") or []))
delset = set()
for line in sys.stdin:
    line = line.strip()
    if "/" in line:
        ns, nm = line.split("/", 1); delset.add((ns.strip(), nm.strip()))
idx = {(i["metadata"]["namespace"], i["metadata"]["name"]): i for i in ingress}
safe, unsafe = [], []
for (ns, nm) in sorted(delset):
    ing = idx.get((ns, nm))
    if not ing:
        safe.append((ns, nm, "already-absent")); continue
    healthy_paths = []
    for r in ing["spec"].get("rules") or []:
        host = r.get("host")
        for p in (r.get("http") or {}).get("paths") or []:
            b = p.get("backend", {}).get("service", {})
            bn = b.get("name")
            if not bn: continue
            s = svc.get((ns, bn))
            if s and not (s.get("spec") or {}).get("externalName") and ep.get((ns, bn), 0) > 0:
                healthy_paths.append(f"{host}->{bn}(eps={ep.get((ns,bn),0)})")
    if healthy_paths:
        unsafe.append((ns, nm, ";".join(healthy_paths)))
    else:
        safe.append((ns, nm, "dead-ext-only"))
print(f"SAFE={len(safe)} UNSAFE={len(unsafe)}")
for ns, nm, why in unsafe:
    print(f"  UNSAFE {ns}/{nm}  {why}")
print("---SAFE-DELETE---")
for ns, nm, why in safe:
    if why != "already-absent":
        print(f"{ns}/{nm}")
