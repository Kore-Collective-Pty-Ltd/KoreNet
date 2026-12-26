"""Read-only KoreNet ingress audit.

Stage 1: parse the local cluster inventory dump (ingress/svc/deploy/endpoints)
and build, per host: the claiming ingress(es), backend service(s), whether it is
a split-brain (>1 ingress or cross-namespace ExternalName), the backing
deployment image, and heuristic role (SPA / front-end / back-end) plus whether
the deployment wires Redis and Postgres (Azure vs in-memory).

No mutation. No cluster calls. Pure analysis of the JSON snapshot.
"""

from __future__ import annotations

import json
import os
import sys
from collections import defaultdict

D = os.path.join(os.environ.get("TEMP", "/tmp"), "korenet_audit")


def load(name):
    with open(os.path.join(D, name), "r", encoding="utf-8") as fh:
        return json.load(fh)


ingress = load("ingress.json")["items"]
svc = load("svc.json")["items"]
deploy = load("deploy.json")["items"]
endpoints = load("endpoints.json")["items"]

# --- index services + endpoints + deployments by (ns, name) ---
svc_idx = {}
for s in svc:
    m = s["metadata"]
    svc_idx[(m["namespace"], m["name"])] = s

ep_count = {}
for e in endpoints:
    m = e["metadata"]
    n = 0
    for subset in e.get("subsets") or []:
        n += len(subset.get("addresses") or [])
    ep_count[(m["namespace"], m["name"])] = n

deploy_idx = {}
for dp in deploy:
    m = dp["metadata"]
    deploy_idx[(m["namespace"], m["name"])] = dp


def deploy_for_service(ns, s):
    """Best-effort match a service to a deployment via selector labels."""
    sel = (s.get("spec") or {}).get("selector") or {}
    if not sel:
        return None
    for dp in deploy:
        if dp["metadata"]["namespace"] != ns:
            continue
        labels = ((dp["spec"].get("template") or {}).get("metadata") or {}).get(
            "labels"
        ) or {}
        if all(labels.get(k) == v for k, v in sel.items()):
            return dp
    return None


def analyze_deploy(dp):
    """Return image, redis/postgres wiring, role heuristic from a deployment."""
    if not dp:
        return {}
    spec = (dp["spec"].get("template") or {}).get("spec") or {}
    containers = spec.get("containers") or []
    images = [c.get("image", "") for c in containers]
    env_blob = []
    for c in containers:
        for e in c.get("env") or []:
            env_blob.append(f"{e.get('name','')}={e.get('value','')}")
        for ef in c.get("envFrom") or []:
            ref = ef.get("configMapRef") or ef.get("secretRef") or {}
            env_blob.append(f"envFrom:{ref.get('name','')}")
    blob = " ".join(env_blob).lower() + " " + " ".join(images).lower()

    redis = "redis" in blob
    pg = any(
        k in blob
        for k in [
            "postgres",
            "postgresql",
            "pg_connection",
            "pgconnection",
            "npgsql",
            "pg_host",
            "database_url",
        ]
    )
    # An Azure-hosted Postgres hostname always contains both "postgres" and
    # "azure", so this single predicate covers it without naming the host.
    pg_azure = "azure" in blob and pg
    inmem = "in-memory" in blob or "inmemory" in blob or "memory_store" in blob
    img = images[0] if images else ""
    low = img.lower()
    if any(
        k in low
        for k in [
            "nginx",
            "spa",
            "frontend",
            "front-end",
            "portal",
            "dashboard",
            "ui",
            "web",
        ]
    ):
        role = "front-end"
    elif any(
        k in low
        for k in ["api", "server", "backend", "back-end", "svc", "service", "engine"]
    ):
        role = "back-end"
    else:
        role = "unknown"
    return {
        "image": img,
        "redis": redis,
        "postgres": pg,
        "postgresAzure": bool(pg_azure),
        "inMemoryHint": inmem,
        "roleHint": role,
    }


# --- build host -> claiming ingresses ---
host_ingresses = defaultdict(list)
for ing in ingress:
    m = ing["metadata"]
    spec = ing["spec"]
    tls_hosts = set()
    for t in spec.get("tls") or []:
        for h in t.get("hosts") or []:
            tls_hosts.add(h)
    for r in spec.get("rules") or []:
        host = r.get("host")
        if not host:
            continue
        backends = []
        for p in (r.get("http") or {}).get("paths") or []:
            b = p.get("backend", {}).get("service", {})
            backends.append(
                {
                    "svc": b.get("name"),
                    "port": (b.get("port") or {}).get("number"),
                    "path": p.get("path", "/"),
                }
            )
        host_ingresses[host].append(
            {
                "ns": m["namespace"],
                "name": m["name"],
                "created": m.get("creationTimestamp"),
                "class": spec.get("ingressClassName"),
                "tls": host in tls_hosts,
                "backends": backends,
            }
        )


def svc_detail(ns, name):
    s = svc_idx.get((ns, name))
    if not s:
        return {"exists": False}
    sp = s.get("spec") or {}
    d = {
        "exists": True,
        "type": sp.get("type"),
        "externalName": sp.get("externalName"),
        "endpoints": ep_count.get((ns, name), 0),
        "selectorless": not bool(sp.get("selector")),
    }
    dp = deploy_for_service(ns, s)
    d.update(analyze_deploy(dp))
    return d


def report_host(host):
    ings = host_ingresses.get(host, [])
    print(f"\n=== {host} ===")
    print(f"  claiming ingresses: {len(ings)}  (split-brain={len(ings)>1})")
    for i in sorted(ings, key=lambda x: x["created"] or ""):
        print(
            f"  - {i['ns']}/{i['name']}  created={i['created']} class={i['class']} tls={i['tls']}"
        )
        for b in i["backends"]:
            det = svc_detail(i["ns"], b["svc"]) if b["svc"] else {}
            if det.get("externalName"):
                print(
                    f"      backend {b['svc']}:{b['port']}{b['path']} -> EXTERNALNAME {det['externalName']} (nginx 504-prone)"
                )
            else:
                print(
                    f"      backend {b['svc']}:{b['port']}{b['path']} type={det.get('type')} eps={det.get('endpoints')} selectorless={det.get('selectorless')} img={det.get('image')} redis={det.get('redis')} pg={det.get('postgres')} pgAzure={det.get('postgresAzure')} role={det.get('roleHint')}"
                )


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--host":
        for h in args[1:]:
            # allow substring match
            matches = (
                [x for x in host_ingresses if args[1] in x] if len(args) == 2 else [h]
            )
            for mm in matches:
                report_host(mm)
    elif args and args[0] == "--splitbrains":
        sb = {h: v for h, v in host_ingresses.items() if len(v) > 1}
        print(f"TOTAL hosts={len(host_ingresses)}  split-brain hosts={len(sb)}")
        for h in sorted(sb):
            nss = sorted({i["ns"] for i in sb[h]})
            print(f"  {h}  ingresses={len(sb[h])}  ns={nss}")
    else:
        print(f"TOTAL unique hosts={len(host_ingresses)}")
        print(f"TOTAL ingress objects={len(ingress)}")
        sb = {h: v for h, v in host_ingresses.items() if len(v) > 1}
        print(f"split-brain hosts={len(sb)}")
