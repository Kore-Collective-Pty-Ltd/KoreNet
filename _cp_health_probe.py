import urllib.request
import json

r = urllib.request.urlopen("http://localhost:8080/control-plane/fleet/health", timeout=30)
data = json.loads(r.read())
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
