#!/usr/bin/env python3
"""Fix services in default namespace that use named targetPorts but have no endpoints.
Patches them to use numeric targetPort 8080 (or 50051 for grpc)."""
import subprocess, json

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()

print("[*] Loading services in default namespace...")
rc, out, err = run([KUBECTL, "get", "svc", "-n", "default", "-o", "json"])
svcs = json.loads(out)

patched = 0
skipped = 0
failed = 0

for svc in svcs["items"]:
    name = svc["metadata"]["name"]
    ports = svc.get("spec", {}).get("ports", [])
    
    # Check if any port uses a named targetPort
    has_named = any(isinstance(p.get("targetPort", 0), str) for p in ports)
    if not has_named:
        skipped += 1
        continue
    
    # Build patched ports - replace named targetPorts
    new_ports = []
    for p in ports:
        tp = p.get("targetPort", 80)
        if isinstance(tp, str):
            # Map common named ports to numbers
            port_num = p.get("port", 80)
            if tp == "grpc" or port_num == 50051:
                tp = 50051
            else:
                tp = 8080
        new_ports.append({
            "name": p.get("name", "http"),
            "port": p["port"],
            "protocol": p.get("protocol", "TCP"),
            "targetPort": tp
        })
    
    patch = json.dumps({"spec": {"ports": new_ports}})
    rc, out, err = run([KUBECTL, "patch", "svc", name, "-n", "default",
                        "--type=merge", f"--patch={patch}"])
    if rc == 0:
        patched += 1
        print(f"  PATCHED: {name}")
    else:
        failed += 1
        print(f"  FAILED: {name}: {err[:80]}")

print(f"\n[*] Results: {patched} patched, {failed} failed, {skipped} skipped")
print("DONE")
