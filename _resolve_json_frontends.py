"""Resolve the backends behind the frontend-named hosts that serve JSON, plus CRM/trading candidates."""
import json
import subprocess

HOSTS = ["command-dashboard.korenet.cloud", "frontend.korenet.cloud",
         "moneysupply.korenet.cloud", "treasury-dashboard-build.korenet.cloud",
         "unify.korenet.cloud",
         # decision context
         "kcm1.korenet.cloud", "crm.korenet.cloud",
         "trading.korenet.cloud", "koretradex.korenet.cloud"]


def kget(kind):
    return json.loads(subprocess.run(
        ["kubectl", "get", kind, "-A", "-o", "json", "--request-timeout=90s"],
        capture_output=True, text=True, check=True).stdout)["items"]


ings, svcs, deps = kget("ing"), kget("svc"), kget("deploy")


def backends(ns, svc_name):
    svc = next((s for s in svcs if s["metadata"]["namespace"] == ns
                and s["metadata"]["name"] == svc_name), None)
    if not svc:
        return ["<NO SUCH SERVICE>"]
    sel = svc["spec"].get("selector") or {}
    if not sel:
        return [f"<ExternalName {svc['spec'].get('externalName')}>"]
    out = []
    for d in deps:
        if d["metadata"]["namespace"] != ns:
            continue
        lbl = d["spec"]["template"]["metadata"].get("labels", {}) or {}
        if all(lbl.get(k) == v for k, v in sel.items()):
            imgs = [c.get("image", "").split("/")[-1]
                    for c in d["spec"]["template"]["spec"]["containers"]]
            out.append(f"{d['metadata']['name']} {d.get('status',{}).get('readyReplicas') or 0}"
                       f"/{d['spec'].get('replicas') or 0} [{', '.join(imgs)}]")
    return out or ["<NO MATCHING DEPLOYMENT>"]


for host in HOSTS:
    entries = []
    for i in ings:
        for r in (i["spec"].get("rules") or []):
            if r.get("host") != host:
                continue
            for p in ((r.get("http") or {}).get("paths") or []):
                b = (p.get("backend") or {}).get("service") or {}
                if b.get("name"):
                    entries.append((i["metadata"]["creationTimestamp"],
                                    f"{i['metadata']['namespace']}/{i['metadata']['name']}",
                                    i["metadata"]["namespace"], b["name"],
                                    (b.get("port") or {}).get("number")))
    entries.sort()
    print(f"\n=== {host} ===")
    for idx, (ts, ing, ns, sname, port) in enumerate(entries):
        tag = "WINS" if idx == 0 and len(entries) > 1 else ("    " if len(entries) > 1 else "")
        print(f"  {tag} {ing} ({ts[:10]}) -> {ns}/{sname}:{port}")
        for b in backends(ns, sname):
            print(f"         {b}")
    if not entries:
        print("  (no ingress)")
