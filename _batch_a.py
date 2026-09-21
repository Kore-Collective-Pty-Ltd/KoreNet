"""Batch A candidate finder (READ-ONLY dry-run).

A candidate host = the OLDEST (nginx winner) claiming ingress routes to a
default-namespace ExternalName service with 0 live endpoints (dead korenetprod
drift), AND at least one OTHER ingress for the same host routes to a backend
that DOES have live endpoints. Deleting the dead ExternalName ingress(es) lets
the healthy ingress win — exactly the payblockx fix.

Emits the delete list (ns/name) + the healthy fallback backend per host.
Prints machine-readable DELETE lines for the executor.
"""
from __future__ import annotations

import json
import os
from collections import defaultdict

D = os.path.join(os.environ.get("TEMP", "/tmp"), "korenet_audit")


def load(name):
    with open(os.path.join(D, name), "r", encoding="utf-8") as fh:
        return json.load(fh)


ingress = load("ingress.json")["items"]
svc = load("svc.json")["items"]
endpoints = load("endpoints.json")["items"]

svc_idx = {(s["metadata"]["namespace"], s["metadata"]["name"]): s for s in svc}
ep_count = {}
for e in endpoints:
    m = e["metadata"]
    ep_count[(m["namespace"], m["name"])] = sum(
        len(ss.get("addresses") or []) for ss in (e.get("subsets") or [])
    )

host_ings = defaultdict(list)
for ing in ingress:
    m = ing["metadata"]
    spec = ing["spec"]
    for r in spec.get("rules") or []:
        host = r.get("host")
        if not host:
            continue
        backends = []
        for p in (r.get("http") or {}).get("paths") or []:
            b = p.get("backend", {}).get("service", {})
            if b.get("name"):
                backends.append((m["namespace"], b["name"]))
        host_ings[host].append({
            "ns": m["namespace"], "name": m["name"],
            "created": m.get("creationTimestamp") or "", "backends": backends,
        })


def backend_health(ns, name):
    s = svc_idx.get((ns, name))
    if not s:
        return {"exists": False, "ext": None, "eps": 0}
    sp = s.get("spec") or {}
    return {"exists": True, "ext": sp.get("externalName"),
            "eps": ep_count.get((ns, name), 0)}


candidates = []
for host, ings in host_ings.items():
    if len(ings) < 2:
        continue
    ordered = sorted(ings, key=lambda x: x["created"])
    winner = ordered[0]
    # winner backend health
    win_dead_ext = False
    win_delete = []
    for (ns, name) in winner["backends"]:
        h = backend_health(ns, name)
        if h["ext"] and h["eps"] == 0 and winner["ns"] == "default":
            win_dead_ext = True
    if not win_dead_ext:
        continue
    # find a healthy fallback in a LATER ingress
    healthy_fallback = None
    for i in ordered[1:]:
        for (ns, name) in i["backends"]:
            h = backend_health(ns, name)
            if h["exists"] and not h["ext"] and h["eps"] > 0:
                healthy_fallback = (i["ns"], i["name"], f"{ns}/{name}", h["eps"])
                break
        if healthy_fallback:
            break
    if not healthy_fallback:
        continue
    # delete = every default-ns ExternalName-dead ingress OLDER than the healthy one
    healthy_created = None
    for i in ordered:
        if (i["ns"], i["name"]) == (healthy_fallback[0], healthy_fallback[1]):
            healthy_created = i["created"]
            break
    to_delete = []
    for i in ordered:
        if i["created"] >= (healthy_created or ""):
            continue
        dead_ext = any(
            (backend_health(ns, name)["ext"] and backend_health(ns, name)["eps"] == 0)
            for (ns, name) in i["backends"]
        )
        if i["ns"] == "default" and dead_ext:
            to_delete.append((i["ns"], i["name"]))
    if to_delete:
        candidates.append({
            "host": host,
            "delete": to_delete,
            "fallback_ingress": f"{healthy_fallback[0]}/{healthy_fallback[1]}",
            "fallback_backend": healthy_fallback[2],
            "fallback_eps": healthy_fallback[3],
        })

candidates.sort(key=lambda c: c["host"])
print(f"BATCH_A_CANDIDATES={len(candidates)}")
for c in candidates:
    dl = ";".join(f"{ns}/{nm}" for ns, nm in c["delete"])
    print(f"  {c['host']:42} delete=[{dl}] -> {c['fallback_ingress']} "
          f"backend={c['fallback_backend']} eps={c['fallback_eps']}")
# machine-readable
print("---DELETE-LINES---")
for c in candidates:
    for ns, nm in c["delete"]:
        print(f"DEL\t{ns}\t{nm}\t{c['host']}")
