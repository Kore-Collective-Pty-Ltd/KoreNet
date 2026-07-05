import json
import subprocess
from collections import Counter

nodes = json.loads(subprocess.run(["kubectl", "get", "nodes", "-o", "json"],
                                   capture_output=True, text=True).stdout)
notready = []
for n in nodes["items"]:
    conds = {c["type"]: c for c in n["status"].get("conditions", [])}
    ready = conds.get("Ready", {})
    if ready.get("status") != "True":
        notready.append((n["metadata"]["name"], ready.get("reason"),
                         ready.get("status"), ready.get("lastTransitionTime", "?")))

print(f"NotReady nodes: {len(notready)}")
for name, reason, status, since in notready:
    print(f"  {name}\n     reason={reason} status={status} since={since}")

# pod states on those nodes
nrset = {x[0] for x in notready}
pods = json.loads(subprocess.run(["kubectl", "get", "pods", "-A", "-o", "json"],
                                 capture_output=True, text=True).stdout)
phase = Counter()
for p in pods["items"]:
    if p["spec"].get("nodeName") in nrset:
        phase[p["status"].get("phase", "?")] += 1
print(f"\npods on NotReady nodes by phase: {dict(phase)}")
