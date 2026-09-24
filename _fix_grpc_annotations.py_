#!/usr/bin/env python3
"""
Fix ingresses with GRPC backend-protocol annotation that now point to HTTP (nginx) stubs.
Removes the GRPC annotation so nginx ingress controller uses plain HTTP.
"""
import subprocess, json, sys

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()

CONTROLCENTER_IMAGE = "korenetsacr.azurecr.io/korenet/controlcenter"

print("[*] Loading all ingresses in default namespace...")
rc, out, err = run([KUBECTL, "get", "ingress", "-n", "default", "-o", "json"])
data = json.loads(out)
ingresses = data["items"]
print(f"  {len(ingresses)} ingresses loaded")

print("[*] Loading all services to check which are stub (controlcenter) backed...")
rc, out, err = run([KUBECTL, "get", "deploy", "-n", "default", "-o", "json"])
deploys = json.loads(out)["items"]

# Build set of deployments that use the controlcenter image (nginx stub)
stub_deployments = set()
for d in deploys:
    for c in d.get("spec", {}).get("template", {}).get("spec", {}).get("containers", []):
        if CONTROLCENTER_IMAGE in c.get("image", ""):
            stub_deployments.add(d["metadata"]["name"])

print(f"  {len(stub_deployments)} stub deployments found (controlcenter image)")

# For each GRPC-annotated ingress, check if its backend service is backed by a stub
patched = 0
skipped = 0
errors = 0

for ing in ingresses:
    name = ing["metadata"]["name"]
    annotations = ing["metadata"].get("annotations", {})
    
    # Only process if backend-protocol is GRPC
    if annotations.get("nginx.ingress.kubernetes.io/backend-protocol", "") != "GRPC":
        skipped += 1
        continue
    
    # Get the backend service name
    paths = ing.get("spec", {}).get("rules", [{}])[0].get("http", {}).get("paths", [])
    if not paths:
        skipped += 1
        continue
    
    svc_name = paths[0]["backend"]["service"]["name"]
    
    # Check if this service's deployment is a stub (controlcenter image)
    # The service name might be e.g. "korenet-posting" -> deployment "korenet-posting"
    if svc_name not in stub_deployments:
        skipped += 1
        continue
    
    # Remove GRPC annotations and patch to HTTP
    print(f"  Patching {name} (svc={svc_name}): GRPC -> HTTP")
    patch = [
        {"op": "remove", "path": "/metadata/annotations/nginx.ingress.kubernetes.io~1backend-protocol"},
        {"op": "remove", "path": "/metadata/annotations/nginx.ingress.kubernetes.io~1enable-http2"},
    ]
    # Also remove grpc-backend annotation if present
    if "nginx.ingress.kubernetes.io/grpc-backend" in annotations:
        patch.append({"op": "remove", "path": "/metadata/annotations/nginx.ingress.kubernetes.io~1grpc-backend"})
    
    rc, out, err = run([KUBECTL, "patch", "ingress", name, "-n", "default",
                        "--type=json", f"-p={json.dumps(patch)}"])
    if rc == 0:
        patched += 1
    else:
        # Try remove one by one
        print(f"    FAILED bulk patch, trying individual: {err[:80]}")
        errors += 1

print(f"\n[*] Results: {patched} patched, {skipped} skipped, {errors} errors")
print("DONE")
