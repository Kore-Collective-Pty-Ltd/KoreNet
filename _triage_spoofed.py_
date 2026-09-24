"""Triage every spoofed deployment: what it is, whether it can be rebuilt, and its risk tier.

A workload is only rebuildable if a real source module exists. Anything without source
cannot be made honest by rebuilding - it needs an explicit decision, not a guess.
"""
import json
import pathlib
import re
import subprocess
import sys

CTX = "akskoreneet"
REPO = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\Code\kn-ignginx")
SIG = ("aW1wb3J0IHNvY2tldD", "dXNlIElPOjpTb2NrZXQ", "nc -l", "while true")

FINANCIAL = {
    "cardtokenvault", "korenet-cardtokenvault", "escrow", "flashloan", "koreexchange",
    "korebridge", "koreid", "korenet-koreid", "korenet-accounts-orchestrator",
    "cryptohostservice", "card-pairing-portal", "cards-portal", "koreledger", "bonds",
    "green-bonds", "gfv-tokens", "crypto", "koredex", "carbon-credits",
}


def kube(args):
    return subprocess.run(["kubectl", "--context", CTX, "--request-timeout=180s"] + args,
                          capture_output=True, text=True)


deps = json.loads(kube(["get", "deploy", "-A", "-o", "json"]).stdout)
ings = json.loads(kube(["get", "ingress", "-A", "-o", "json"]).stdout)

host_by_svc = {}
for i in ings["items"]:
    for r in i["spec"].get("rules", []):
        for p in ((r.get("http") or {}).get("paths") or []):
            svc = p.get("backend", {}).get("service", {}).get("name")
            if svc:
                host_by_svc.setdefault(svc, set()).add(r.get("host"))

# candidate source dirs, indexed by squashed lowercase name
dirs = {}
for d in REPO.iterdir():
    if d.is_dir():
        dirs[re.sub(r"[^a-z0-9]", "", d.name.lower())] = d.name

rows = []
for it in deps["items"]:
    ns, n = it["metadata"]["namespace"], it["metadata"]["name"]
    for c in it["spec"]["template"]["spec"].get("containers", []):
        blob = json.dumps(c.get("command", [])) + json.dumps(c.get("args", []))
        if not any(s in blob for s in SIG):
            continue
        key = re.sub(r"[^a-z0-9]", "", n.lower())
        src = dirs.get(key + "module") or dirs.get(key)
        if src and not (REPO / src).glob("*.csproj"):
            pass
        has_csproj = bool(src and list((REPO / src).glob("*.csproj")))
        rows.append({
            "ns": ns, "name": n,
            "image": c.get("image", "").split("/")[-1],
            "replicas": it["spec"].get("replicas"),
            "argocd": bool(it["metadata"].get("annotations", {}).get("argocd.argoproj.io/tracking-id")),
            "hosts": sorted(host_by_svc.get(n, []) or []),
            "src": src if has_csproj else None,
            "tier": "FINANCIAL" if n in FINANCIAL else "standard",
        })
        break

rows.sort(key=lambda r: (r["tier"] != "FINANCIAL", r["name"]))
build = [r for r in rows if r["src"]]
nosrc = [r for r in rows if not r["src"]]
print(f"  spoofed total       : {len(rows)}")
print(f"  rebuildable (source): {len(build)}")
print(f"  NO source           : {len(nosrc)}")
print(f"  argocd-tracked      : {sum(1 for r in rows if r['argocd'])}")
print("\n  === REBUILDABLE ===")
for r in build:
    print(f"   {r['tier']:<10} {r['ns']:<12} {r['name']:<34} src={r['src']:<32} hosts={','.join(r['hosts'])[:40]}")
print("\n  === NO SOURCE (cannot rebuild - needs a decision) ===")
for r in nosrc:
    print(f"   {r['tier']:<10} {r['ns']:<12} {r['name']:<34} img={r['image'][:30]:<30} hosts={','.join(r['hosts'])[:40]}")
pathlib.Path("_spoof_triage.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
