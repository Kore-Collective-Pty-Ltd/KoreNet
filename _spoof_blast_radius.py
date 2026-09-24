"""Read-only blast-radius analysis for the fake-health-responder workloads.

For each spoofing deployment: find the Services whose selector matches its pod labels,
then the Ingresses routing to those Services. Anything with an Ingress is public-facing
and cannot be deleted without breaking a hostname.
"""
import json
import subprocess

def kget(kind):
    r = subprocess.run(["kubectl", "get", kind, "-A", "-o", "json", "--request-timeout=90s"],
                       capture_output=True, text=True)
    r.check_returncode()
    return json.loads(r.stdout)["items"]

spoof = json.load(open("_health_spoof_report.json", encoding="utf-8"))
deploys = {(d["metadata"]["namespace"], d["metadata"]["name"]): d for d in kget("deploy")}
services = kget("svc")
ingresses = kget("ing")

# Service -> ingress hosts routing to it
svc_hosts = {}
for ing in ingresses:
    ns = ing["metadata"]["namespace"]
    for rule in ing["spec"].get("rules") or []:
        host = rule.get("host", "*")
        http = rule.get("http") or {}
        for p in http.get("paths") or []:
            b = (p.get("backend") or {}).get("service") or {}
            if b.get("name"):
                svc_hosts.setdefault((ns, b["name"]), set()).add(host)

rows = []
for s in spoof:
    ns, name = s["ns"], s["name"]
    d = deploys.get((ns, name))
    if not d:
        continue
    labels = d["spec"]["template"]["metadata"].get("labels", {}) or {}
    matched, hosts = [], set()
    for svc in services:
        if svc["metadata"]["namespace"] != ns:
            continue
        sel = svc["spec"].get("selector") or {}
        if not sel:
            continue
        if all(labels.get(k) == v for k, v in sel.items()):
            sname = svc["metadata"]["name"]
            matched.append(sname)
            hosts |= svc_hosts.get((ns, sname), set())
    rows.append({"ns": ns, "name": name, "ready": s["ready"], "desired": s["desired"],
                 "image": s["image"], "services": matched, "hosts": sorted(hosts)})

public = [r for r in rows if r["hosts"]]
svc_only = [r for r in rows if not r["hosts"] and r["services"]]
orphan = [r for r in rows if not r["hosts"] and not r["services"]]

print(f"TOTAL spoofing workloads analysed: {len(rows)}\n")
print(f"=== TIER 1: PUBLIC (ingress hostname points at it) — {len(public)} ===")
for r in sorted(public, key=lambda x: (x["ns"], x["name"])):
    print(f"  {r['ns']}/{r['name']}  ready={r['ready']}/{r['desired']}")
    print(f"      hosts   : {', '.join(r['hosts'])}")
    print(f"      services: {', '.join(r['services'])}")

print(f"\n=== TIER 2: INTERNAL (Service exists, no ingress) — {len(svc_only)} ===")
for r in sorted(svc_only, key=lambda x: (x["ns"], x["name"])):
    print(f"  {r['ns']}/{r['name']:<40} ready={r['ready']}/{r['desired']}  svc={','.join(r['services'])}")

print(f"\n=== TIER 3: ORPHAN (no Service at all — nothing can reach it) — {len(orphan)} ===")
for r in sorted(orphan, key=lambda x: (x["ns"], x["name"])):
    print(f"  {r['ns']}/{r['name']:<40} ready={r['ready']}/{r['desired']}")

json.dump({"public": public, "internal": svc_only, "orphan": orphan},
          open("_spoof_blast_radius.json", "w", encoding="utf-8"), indent=2)
print("\nwrote _spoof_blast_radius.json")
