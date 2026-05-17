#!/usr/bin/env python3
"""
Fix services whose targetPort does NOT match 8080 but whose backend deployment
uses the controlcenter stub image (which only serves port 8080).
Patches all such service ports to targetPort=8080.
"""
import subprocess, json

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"
CONTROLCENTER_IMAGE = "korenetsacr.azurecr.io/korenet/controlcenter"

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()

print("[*] Loading stub deployments...")
rc, out, err = run([KUBECTL, "get", "deploy", "-n", "default", "-o", "json"])
deploys = json.loads(out)["items"]
stub_selectors = {}  # deploy_name -> selector labels
for d in deploys:
    for c in d.get("spec", {}).get("template", {}).get("spec", {}).get("containers", []):
        if CONTROLCENTER_IMAGE in c.get("image", ""):
            sel = d.get("spec", {}).get("selector", {}).get("matchLabels", {})
            stub_selectors[d["metadata"]["name"]] = sel
print(f"  {len(stub_selectors)} stub deployments found")

print("[*] Loading all services in default namespace...")
rc, out, err = run([KUBECTL, "get", "svc", "-n", "default", "-o", "json"])
services = json.loads(out)["items"]
print(f"  {len(services)} services loaded")

patched = 0
skipped = 0
errors = 0

for svc in services:
    svc_name = svc["metadata"]["name"]
    svc_selector = svc.get("spec", {}).get("selector", {})
    
    # Skip if no selector
    if not svc_selector:
        skipped += 1
        continue
    
    # Check if this service's selector matches a stub deployment's pod selector
    is_stub_service = False
    for dep_name, dep_sel in stub_selectors.items():
        if dep_sel and all(svc_selector.get(k) == v for k, v in dep_sel.items()):
            is_stub_service = True
            break
    
    if not is_stub_service:
        skipped += 1
        continue
    
    # Check if any port has a targetPort that is NOT 8080
    ports = svc.get("spec", {}).get("ports", [])
    needs_fix = False
    for p in ports:
        tp = p.get("targetPort", 8080)
        if str(tp) not in ("8080", "http"):
            needs_fix = True
            break
    
    if not needs_fix:
        skipped += 1
        continue
    
    # Build a patch: set ALL port targetPorts to 8080 (stub only serves 8080)
    # For grpc ports (50051), we keep them but redirect to 8080
    new_ports = []
    for p in ports:
        tp = p.get("targetPort", 8080)
        if str(tp) not in ("8080", "http"):
            new_p = dict(p)
            new_p["targetPort"] = 8080
            new_ports.append(new_p)
            print(f"  Fixing [{svc_name}] port {p.get('port')} targetPort {tp} -> 8080")
        else:
            new_ports.append(p)
    
    patch = {"spec": {"ports": new_ports}}
    rc, out, err = run([KUBECTL, "patch", "svc", svc_name, "-n", "default",
                        "--type=merge", f"-p={json.dumps(patch)}"])
    if rc == 0:
        patched += 1
    else:
        print(f"    FAILED [{svc_name}]: {err[:120]}")
        errors += 1

print(f"\n[*] Results: {patched} patched, {skipped} skipped, {errors} errors")
print("DONE")
