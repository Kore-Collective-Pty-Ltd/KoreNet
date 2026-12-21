"""Audit the kcm1 / crm / trading / compliance / unify workloads for the stub-spoof pattern."""
import json
import subprocess

GROUPS = {
    "kcm1": ("kcm1", "kcm-", "kcm1-", "payroll"),
    "crm": ("crm",),
    "trading": ("trading", "trade", "tradex"),
    "compliance": ("compliance", "kyc", "aml", "sanctions"),
    "unify": ("unify", "unified"),
}
SIGS = ("aW1wb3J0IHNvY2tldD", "dXNlIElPOjpTb2NrZXQ", "nc -l")

items = json.loads(subprocess.run(
    ["kubectl", "get", "deploy", "-A", "-o", "json", "--request-timeout=90s"],
    capture_output=True, text=True, check=True).stdout)["items"]

ings = json.loads(subprocess.run(
    ["kubectl", "get", "ing", "-A", "-o", "json", "--request-timeout=90s"],
    capture_output=True, text=True, check=True).stdout)["items"]

svc_hosts = {}
for ing in ings:
    ns = ing["metadata"]["namespace"]
    for rule in ing["spec"].get("rules") or []:
        for p in ((rule.get("http") or {}).get("paths") or []):
            b = (p.get("backend") or {}).get("service") or {}
            if b.get("name"):
                svc_hosts.setdefault((ns, b["name"]), set()).add(rule.get("host", "*"))

services = json.loads(subprocess.run(
    ["kubectl", "get", "svc", "-A", "-o", "json", "--request-timeout=90s"],
    capture_output=True, text=True, check=True).stdout)["items"]

seen = set()
for label, pats in GROUPS.items():
    print(f"\n{'='*76}\n=== {label.upper()} ===")
    rows = []
    for d in items:
        name = d["metadata"]["name"]
        low = name.lower()
        if not any(p in low for p in pats):
            continue
        key = (d["metadata"]["namespace"], name)
        if key in seen:
            continue
        seen.add(key)
        sp = d["spec"]["template"]["spec"]
        containers = sp["containers"]
        spoofed = [c["name"] for c in containers if any(s in json.dumps(c) for s in SIGS)]
        c0 = containers[0]
        labels = sp["metadata"].get("labels", {}) if sp.get("metadata") else {}
        labels = d["spec"]["template"]["metadata"].get("labels", {}) or {}
        hosts = set()
        for svc in services:
            if svc["metadata"]["namespace"] != key[0]:
                continue
            sel = svc["spec"].get("selector") or {}
            if sel and all(labels.get(k) == v for k, v in sel.items()):
                hosts |= svc_hosts.get((key[0], svc["metadata"]["name"]), set())
        rows.append({
            "ns": key[0], "name": name,
            "ready": d.get("status", {}).get("readyReplicas") or 0,
            "desired": d["spec"].get("replicas") or 0,
            "image": c0.get("image", ""),
            "spoof": spoofed,
            "containers": [c["name"] for c in containers],
            "hosts": sorted(hosts),
        })
    for r in sorted(rows, key=lambda x: (x["ns"], x["name"])):
        flag = "SPOOF" if r["spoof"] else "     "
        print(f"  [{flag}] {r['ns']}/{r['name']}  {r['ready']}/{r['desired']}")
        print(f"          image: {r['image']}")
        if r["spoof"]:
            print(f"          spoof containers: {r['spoof']} of {r['containers']}")
        if r["hosts"]:
            print(f"          hosts: {', '.join(r['hosts'])}")
    if not rows:
        print("  (no deployments matched)")
