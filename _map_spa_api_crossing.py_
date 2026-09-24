"""Map host -> ingress -> service -> deployment -> image for the kcm1/trading/unify/admin cluster of hosts.

Reveals SPA-vs-API crossings: an ingress whose hostname implies one app but whose backend
deployment runs a different image (e.g. a *-frontend image serving an API host, or the
korenet-api image serving a SPA host).
"""
import json
import re
import subprocess

PATTERNS = re.compile(
    r"^(kcm1?|trading|trade|koretradex|unify|unified|admin|one|apex|portal)",
    re.I)


def kget(kind):
    return json.loads(subprocess.run(
        ["kubectl", "get", kind, "-A", "-o", "json", "--request-timeout=90s"],
        capture_output=True, text=True, check=True).stdout)["items"]


ings, svcs, deps = kget("ing"), kget("svc"), kget("deploy")

# service -> deployments whose pod labels the service selects
def deploys_for(ns, svc_name):
    svc = next((s for s in svcs if s["metadata"]["namespace"] == ns
                and s["metadata"]["name"] == svc_name), None)
    if not svc:
        return ["<NO SUCH SERVICE>"], None
    sel = svc["spec"].get("selector") or {}
    if not sel:
        et = svc["spec"].get("externalName")
        return ([f"<ExternalName -> {et}>"] if et else ["<no selector>"]), None
    out = []
    for d in deps:
        if d["metadata"]["namespace"] != ns:
            continue
        labels = d["spec"]["template"]["metadata"].get("labels", {}) or {}
        if all(labels.get(k) == v for k, v in sel.items()):
            imgs = [c.get("image", "") for c in d["spec"]["template"]["spec"]["containers"]]
            ready = d.get("status", {}).get("readyReplicas") or 0
            out.append((d["metadata"]["name"], imgs, ready,
                        d["spec"].get("replicas") or 0))
    return out or ["<NO MATCHING DEPLOYMENT - endpoints will be empty>"], sel


rows = {}
for ing in ings:
    ns = ing["metadata"]["namespace"]
    for rule in ing["spec"].get("rules") or []:
        host = rule.get("host") or "*"
        if not PATTERNS.match(host.split(".")[0]):
            continue
        for p in ((rule.get("http") or {}).get("paths") or []):
            b = (p.get("backend") or {}).get("service") or {}
            if not b.get("name"):
                continue
            rows.setdefault(host, []).append({
                "ing": f"{ns}/{ing['metadata']['name']}",
                "created": ing["metadata"]["creationTimestamp"],
                "path": p.get("path", "/"),
                "svc": f"{ns}/{b['name']}",
                "port": (b.get("port") or {}).get("number"),
                "backends": deploys_for(ns, b["name"])[0],
            })

for host in sorted(rows):
    entries = sorted(rows[host], key=lambda e: e["created"])
    winner = entries[0]
    print(f"\n=== {host} ===")
    for e in entries:
        mark = "WINS " if e is winner and len(entries) > 1 else ("     " if len(entries) > 1 else "")
        print(f"  {mark}{e['ing']}  (created {e['created'][:10]})  path={e['path']} -> {e['svc']}:{e['port']}")
        for b in e["backends"]:
            if isinstance(b, tuple):
                name, imgs, ready, desired = b
                print(f"          deploy {name}  {ready}/{desired}")
                for im in imgs:
                    print(f"            image {im}")
            else:
                print(f"          {b}")
    if len(entries) > 1:
        print(f"  !! {len(entries)} ingresses claim this host - oldest wins")
