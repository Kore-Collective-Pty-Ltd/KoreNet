"""Read-only ingress inventory extractor. Parses kubectl ingress JSON dump.

Emits a deduped host -> {namespaces, ingresses, backends, tlsHosts} map to a
temp JSON so the auditor step can probe each unique host once.
"""
import json
import os
import sys

src = os.path.join(os.environ.get("TEMP", "/tmp"), "all_ingress.json")
with open(src, "r", encoding="utf-8") as fh:
    data = json.load(fh)

hosts = {}
items = data.get("items", [])
for ing in items:
    ns = ing.get("metadata", {}).get("namespace", "")
    name = ing.get("metadata", {}).get("name", "")
    spec = ing.get("spec", {})
    tls_hosts = set()
    for t in spec.get("tls", []) or []:
        for h in t.get("hosts", []) or []:
            tls_hosts.add(h)
    for rule in spec.get("rules", []) or []:
        host = rule.get("host")
        if not host:
            continue
        entry = hosts.setdefault(
            host,
            {"host": host, "namespaces": set(), "ingresses": set(),
             "backends": set(), "tls": False, "paths": set()},
        )
        entry["namespaces"].add(ns)
        entry["ingresses"].add(f"{ns}/{name}")
        if host in tls_hosts:
            entry["tls"] = True
        http = (rule.get("http") or {})
        for p in http.get("paths", []) or []:
            path = p.get("path", "/")
            entry["paths"].add(path)
            be = p.get("backend", {}).get("service", {})
            svc = be.get("name", "")
            port = be.get("port", {}).get("number") or be.get("port", {}).get("name") or ""
            if svc:
                entry["backends"].add(f"{svc}:{port}")

# Serialize (sets -> sorted lists)
out = []
for host, e in sorted(hosts.items()):
    out.append({
        "host": host,
        "namespaces": sorted(e["namespaces"]),
        "ingressCount": len(e["ingresses"]),
        "backends": sorted(e["backends"]),
        "tls": e["tls"],
        "paths": sorted(e["paths"]),
    })

dst = os.path.join(os.environ.get("TEMP", "/tmp"), "ingress_hosts.json")
with open(dst, "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=None)

print(f"total ingress objects = {len(items)}")
print(f"unique hosts = {len(out)}")
print(f"hosts with TLS = {sum(1 for x in out if x['tls'])}")
# show the paylockx/payblockx entries specifically
for x in out:
    if "paylockx" in x["host"] or "payblockx" in x["host"]:
        print("  MATCH", x["host"], "ns=", x["namespaces"], "backends=", x["backends"], "tls=", x["tls"])
print(f"wrote {dst}")
