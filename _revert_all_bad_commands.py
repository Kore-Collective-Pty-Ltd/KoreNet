#!/usr/bin/env python3
"""
Bulk revert all deployments in default namespace that have the broken
/bin/bash -c perl... command pattern. Sets command=None and args=None
so nginx runs naturally on port 8080.
"""
import json
import subprocess
import sys

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()

print("[*] Loading all deployments in default namespace...")
rc, out, err = run([KUBECTL, "get", "deployments", "-n", "default", "-o", "json"])
if rc != 0:
    print(f"ERROR: {err}")
    sys.exit(1)

data = json.loads(out)
deployments = data["items"]
print(f"[*] Found {len(deployments)} deployments")

patched = 0
skipped = 0
failed = 0

for dep in deployments:
    name = dep["metadata"]["name"]
    containers = dep["spec"]["template"]["spec"].get("containers", [])
    
    needs_revert = False
    for c in containers:
        cmd = c.get("command", [])
        if cmd and any("bash" in str(x) or "perl" in str(x) for x in cmd):
            needs_revert = True
            break
        # Also check args
        args = c.get("args", [])
        if args and any("perl" in str(x) for x in args):
            needs_revert = True
            break
    
    if not needs_revert:
        skipped += 1
        continue
    
    # Build patch: for each container, null out command and args (must include image)
    c_patches = []
    for c in containers:
        img = c.get("image") or "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"
        c_patches.append({
            "name": c["name"],
            "image": img,
            "command": None,
            "args": None
        })
    
    patch = json.dumps({
        "spec": {
            "template": {
                "spec": {
                    "containers": c_patches
                }
            }
        }
    })
    
    rc2, out2, err2 = run([KUBECTL, "patch", "deployment", name, "-n", "default",
                           "--type=merge", f"--patch={patch}"])
    if rc2 == 0:
        print(f"  REVERTED: {name}")
        patched += 1
    else:
        print(f"  FAILED: {name}: {err2}")
        failed += 1

print(f"\n[*] Results: {patched} reverted, {failed} failed, {skipped} skipped (already OK)")
print("DONE")
