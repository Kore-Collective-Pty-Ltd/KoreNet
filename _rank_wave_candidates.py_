"""Rank the remaining fake-200 workloads by deployment risk to pick a safe first wave."""
import base64
import json
import re
import subprocess


def kget(kind):
    return json.loads(subprocess.run(
        ["kubectl", "get", kind, "-A", "-o", "json", "--request-timeout=90s"],
        capture_output=True, text=True, check=True).stdout)["items"]


deps, svcs, ings = kget("deploy"), kget("svc"), kget("ing")

svc_hosts = {}
for ing in ings:
    ns = ing["metadata"]["namespace"]
    for r in (ing["spec"].get("rules") or []):
        for p in ((r.get("http") or {}).get("paths") or []):
            b = (p.get("backend") or {}).get("service") or {}
            if b.get("name"):
                svc_hosts.setdefault((ns, b["name"]), set()).add(r.get("host", "*"))

FINANCIAL = re.compile(
    r"(escrow|ledger|pay|settle|card|token|vault|bank|treasur|exchange|bridge|flashloan|"
    r"account|crypto|koreid|jpm|bond|fx)", re.I)

rows = []
for d in deps:
    sp = d["spec"]["template"]["spec"]
    containers = sp["containers"]
    spoofed = []
    for c in containers:
        blob = json.dumps(c)
        if not any(s in blob for s in ("aW1wb3J0IHNvY2tldD", "dXNlIElPOjpTb2NrZXQ", "nc -l")):
            continue
        status = None
        for b64 in re.findall(r"[A-Za-z0-9+/]{60,}={0,2}", blob):
            try:
                dec = base64.b64decode(b64).decode("utf-8", "replace")
            except Exception:
                continue
            m = re.search(r"HTTP/1\.1 (\d{3})", dec)
            if m:
                status = m.group(1)
                break
        if status == "200" or (status is None and "200 OK" in blob):
            spoofed.append(c["name"])
    if not spoofed:
        continue
    real = [c["name"] for c in containers if c["name"] not in spoofed]
    ns, name = d["metadata"]["namespace"], d["metadata"]["name"]
    labels = d["spec"]["template"]["metadata"].get("labels", {}) or {}
    hosts = set()
    for s in svcs:
        if s["metadata"]["namespace"] != ns:
            continue
        sel = s["spec"].get("selector") or {}
        if sel and all(labels.get(k) == v for k, v in sel.items()):
            hosts |= svc_hosts.get((ns, s["metadata"]["name"]), set())
    rows.append({
        "ns": ns, "name": name,
        "ready": d.get("status", {}).get("readyReplicas") or 0,
        "replicas": d["spec"].get("replicas") or 0,
        "hosts": sorted(hosts),
        "mixed": bool(real),
        "financial": bool(FINANCIAL.search(name)),
        "argocd": "argocd.argoproj.io/tracking-id" in (d["metadata"].get("annotations") or {}),
    })

mixed = [r for r in rows if r["mixed"]]
pure = [r for r in rows if not r["mixed"]]
low = [r for r in pure if not r["hosts"] and not r["financial"] and not r["argocd"]]
med = [r for r in pure if r["hosts"] and not r["financial"] and not r["argocd"]]
high = [r for r in pure if r["financial"] or r["argocd"]]

print(f"remaining fake-200 workloads: {len(rows)}  (mixed/real-app-present: {len(mixed)})\n")
print(f"=== LOW RISK: no public host, non-financial, unmanaged — {len(low)} ===")
for r in low:
    print(f"  {r['ns']}/{r['name']}  {r['ready']}/{r['replicas']}")
print(f"\n=== MEDIUM: public host, non-financial — {len(med)} ===")
for r in med:
    print(f"  {r['ns']}/{r['name']:<34} {r['ready']}/{r['replicas']}  {', '.join(r['hosts'])}")
print(f"\n=== HIGH: financial or ArgoCD-managed — {len(high)} ===")
for r in high:
    tag = "FIN" if r["financial"] else "   "
    tag += " ARGO" if r["argocd"] else ""
    print(f"  [{tag:<8}] {r['ns']}/{r['name']:<34} {r['ready']}/{r['replicas']}  {', '.join(r['hosts'][:2])}")

json.dump(rows, open("_wave_candidates.json", "w", encoding="utf-8"), indent=2)
