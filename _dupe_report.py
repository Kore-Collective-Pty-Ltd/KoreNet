import json
import os
import subprocess
from collections import defaultdict

os.environ["PATH"] = (os.path.expanduser(r"~\.azure-kubectl") + ";" +
                      os.path.expanduser(r"~\.azure-kubelogin") + ";" + os.environ["PATH"])

r = subprocess.run(["kubectl", "get", "ingress", "-A", "-o", "json", "--request-timeout=120s"],
                   capture_output=True, text=True)
items = json.loads(r.stdout)["items"]

# nginx resolves host+path collisions in favour of the OLDEST ingress
claims = defaultdict(list)
for i in items:
    md = i["metadata"]
    created = md.get("creationTimestamp", "")
    for rule in (i.get("spec", {}).get("rules") or []):
        h = rule.get("host")
        if not h:
            continue
        backends = []
        for p in ((rule.get("http") or {}).get("paths") or []):
            svc = ((p.get("backend") or {}).get("service") or {})
            if svc.get("name"):
                port = (svc.get("port") or {}).get("number") or (svc.get("port") or {}).get("name")
                backends.append(f"{svc['name']}:{port}")
        claims[h].append({
            "ingress": f"{md['namespace']}/{md['name']}",
            "created": created,
            "backends": sorted(set(backends)),
        })

dupes = {h: sorted(c, key=lambda x: x["created"]) for h, c in claims.items() if len(c) > 1}

rows = []
for h, c in dupes.items():
    winner = c[0]
    losers = c[1:]
    # only a real conflict if the losers point somewhere different
    wset = set(winner["backends"])
    conflicting = [l for l in losers if set(l["backends"]) != wset]
    rows.append({
        "host": h,
        "claims": len(c),
        "winner": winner["ingress"],
        "winnerBackends": winner["backends"],
        "winnerCreated": winner["created"],
        "shadowed": [{"ingress": l["ingress"], "backends": l["backends"]} for l in losers],
        "backendConflict": len(conflicting) > 0,
        "conflictCount": len(conflicting),
    })

rows.sort(key=lambda x: (-x["conflictCount"], -x["claims"]))
real = [r for r in rows if r["backendConflict"]]
benign = [r for r in rows if not r["backendConflict"]]

print(f"  duplicate hosts total          : {len(rows)}")
print(f"  REAL conflicts (different svc) : {len(real)}")
print(f"  benign (same backend, redundant): {len(benign)}")

print("\n=== TOP REAL CONFLICTS - shadowed ingress points somewhere DIFFERENT ===")
for x in real[:20]:
    print(f"\n  {x['host']}   ({x['claims']} claims, {x['conflictCount']} conflicting)")
    print(f"     SERVES -> {x['winner']}  {x['winnerBackends']}  (created {x['winnerCreated'][:10]})")
    for s in x["shadowed"][:5]:
        flag = "  <-- DEAD" if set(s["backends"]) != set(x["winnerBackends"]) else ""
        print(f"     shadow    {s['ingress']:<58} {s['backends']}{flag}")

out = os.path.join(os.environ["TEMP"], "duplicate_ingress_report.json")
json.dump({"realConflicts": real, "benignDuplicates": benign}, open(out, "w"), indent=2)
print(f"\n  full report -> {out}")
