"""Read-only sweep: find workloads whose container command fakes a 200 health response."""
import json
import subprocess
import sys

SIGNATURES = (
    "aW1wb3J0IHNvY2tldD",      # base64 "import socket..." responder
    "dXNlIElPOjpTb2NrZXQ",      # base64 perl IO::Socket responder
    '{"status":"ok"}',
    "nc -l",
)


def scan(kind):
    raw = subprocess.run(
        ["kubectl", "get", kind, "-A", "-o", "json", "--request-timeout=60s"],
        capture_output=True, text=True,
    )
    if raw.returncode != 0:
        print(f"  !! {kind} query failed: {raw.stderr.strip()[:200]}")
        return []
    items = json.loads(raw.stdout).get("items", [])
    hits = []
    for i in items:
        spec = i["spec"]["template"]["spec"]
        blob = json.dumps(spec)
        matched = [s for s in SIGNATURES if s in blob]
        if not matched:
            continue
        c = spec["containers"][0]
        hits.append({
            "kind": kind,
            "ns": i["metadata"]["namespace"],
            "name": i["metadata"]["name"],
            "image": c.get("image", ""),
            "ready": (i.get("status", {}).get("readyReplicas") or 0),
            "desired": (i["spec"].get("replicas") or 0),
            "noProbes": c.get("livenessProbe") is None and c.get("readinessProbe") is None,
            "sigs": matched,
        })
    return hits


all_hits = []
for kind in ("deploy", "statefulset", "daemonset"):
    all_hits += scan(kind)

print(f"=== WORKLOADS SERVING A FAKE 200 HEALTH RESPONSE: {len(all_hits)} ===")
for h in sorted(all_hits, key=lambda x: (x["ns"], x["name"])):
    print(f"  {h['kind']:<12} {h['ns']:<14} {h['name']:<44} "
          f"ready={h['ready']}/{h['desired']} noProbes={h['noProbes']}")
    print(f"      image={h['image']}")
    print(f"      sigs ={h['sigs']}")

with open("_health_spoof_report.json", "w", encoding="utf-8") as fh:
    json.dump(all_hits, fh, indent=2)
print(f"\nwrote _health_spoof_report.json ({len(all_hits)} entries)")
sys.exit(0)
