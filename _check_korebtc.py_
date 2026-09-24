import subprocess, json, base64

# Get statefulset spec
r = subprocess.run(
    ["kubectl", "get", "statefulset", "korebtc-node-korebtc-node", "-n", "korebtc", "-o", "json"],
    capture_output=True, text=True
)
d = json.loads(r.stdout)
spec = d.get("spec", {}).get("template", {}).get("spec", {})

for c in spec.get("initContainers", []) + spec.get("containers", []):
    print(f"=== Container: {c['name']} ===")
    for e in c.get("env", []):
        print(f"  env: {e['name']} = {e.get('value', e.get('valueFrom', ''))}")
    for vm in c.get("volumeMounts", []):
        print(f"  mount: {vm['mountPath']}")

for v in spec.get("volumes", []):
    keys = list(v.keys())
    print(f"volume: {v['name']} = {keys}")

# Check for any wallet files in pod
print("\n--- Checking for wallet/key files in pod ---")
r2 = subprocess.run(
    ["kubectl", "exec", "-n", "korebtc", "korebtc-node-korebtc-node-0",
     "--", "sh", "-c", "find /data -type f 2>/dev/null | head -40"],
    capture_output=True, text=True
)
print(r2.stdout)
print(r2.stderr[:300] if r2.stderr else "")
