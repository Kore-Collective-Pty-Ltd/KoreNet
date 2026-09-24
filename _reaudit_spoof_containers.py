"""Re-audit: classify each workload by whether a REAL app container exists alongside the spoofer.

The first pass scanned the whole pod spec for the spoof signature but only read containers[0]
for probes, so multi-container pods (real app + spoof sidecar) were mis-flagged.
"""
import json
import subprocess

SIGS = ("aW1wb3J0IHNvY2tldD", "dXNlIElPOjpTb2NrZXQ", "nc -l")


def is_spoof(container):
    blob = json.dumps(container)
    return any(s in blob for s in SIGS)


items = json.loads(subprocess.run(
    ["kubectl", "get", "deploy", "-A", "-o", "json", "--request-timeout=90s"],
    capture_output=True, text=True, check=True).stdout)["items"]

pure, mixed = [], []
for d in items:
    sp = d["spec"]["template"]["spec"]
    containers = sp["containers"]
    spoofed = [c for c in containers if is_spoof(c)]
    if not spoofed:
        continue
    real = [c for c in containers if not is_spoof(c)]
    rec = {
        "ns": d["metadata"]["namespace"],
        "name": d["metadata"]["name"],
        "ready": d.get("status", {}).get("readyReplicas") or 0,
        "desired": d["spec"].get("replicas") or 0,
        "spoofContainers": [c["name"] for c in spoofed],
        "realContainers": [c["name"] for c in real],
    }
    (mixed if real else pure).append(rec)

print(f"=== PURE SPOOF (every container is a fake responder) — {len(pure)} ===")
for r in sorted(pure, key=lambda x: (x["ns"], x["name"])):
    print(f"  {r['ns']}/{r['name']:<42} ready={r['ready']}/{r['desired']}")

print(f"\n=== MIXED (has a REAL container + spoof sidecar) — {len(mixed)} ===")
for r in sorted(mixed, key=lambda x: (x["ns"], x["name"])):
    print(f"  {r['ns']}/{r['name']:<42} ready={r['ready']}/{r['desired']}")
    print(f"      real ={r['realContainers']}")
    print(f"      spoof={r['spoofContainers']}")

json.dump({"pure": pure, "mixed": mixed},
          open("_spoof_reaudit.json", "w", encoding="utf-8"), indent=2)
print(f"\ntotal flagged={len(pure)+len(mixed)}  wrote _spoof_reaudit.json")
