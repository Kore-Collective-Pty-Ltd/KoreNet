import urllib.request
import urllib.error
import json
import hmac
import hashlib
import os
import time

lick_key = os.environ.get("KORE_LICK_HMAC_KEY", "")
ts = str(int(time.time()))
canonical = "fleet_health" + ts
sig = hmac.new(lick_key.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()

req = urllib.request.Request("http://localhost:8080/control-plane/fleet/health")
req.add_header("x-lick-ts", ts)
req.add_header("x-lick-sig", sig)
try:
    r = urllib.request.urlopen(req, timeout=300)
    data = json.loads(r.read())
except urllib.error.HTTPError as e:
    if e.code in (503, 207):
        data = json.loads(e.read())
    else:
        raise
print("Overall:", data["overall_status"])
print("Healthy:", data["healthy_count"])
print("Degraded:", data["degraded_count"])
print("Total probed:", data["total_probed"])
print()

healthy = [x for x in data["results"] if x["reachable"]]
degraded = [x for x in data["results"] if not x["reachable"]]

print("=== HEALTHY ===")
for s in healthy:
    print("  " + s["name"] + " (" + s["domain"] + ")")

print()
print("=== DEGRADED ===")
for s in degraded:
    print("  " + s["name"] + " (" + s["domain"] + ")")
