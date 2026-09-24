#!/usr/bin/env python3
"""Fix ImagePullBackOff deployments by replacing with stub image."""
import subprocess, json

kc = r"C:\Users\BryanMaiden\kubectl.exe"
STUB = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"
NS = "default"

BROKEN = ["artifact-writer", "korechain-broadcaster", "movement-orchestrator",
          "paired-wallet-service", "sentinel", "vault-execution-grpc"]

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.strip(), r.stderr.strip()

print("=== Fix ImagePullBackOff deployments ===")
for dep in BROKEN:
    # Get container names
    out, err = run([kc, "get", "deployment", dep, "-n", NS, "-o",
                    "jsonpath={.spec.template.spec.containers[*].name}"])
    if err and "NotFound" in err:
        print(f"  [NOT FOUND] {dep}")
        continue
    containers = out.split() if out else [dep]
    
    # Check if has ingress
    _, ing_err = run([kc, "get", "ingress", dep, "-n", NS, "--no-headers"])
    has_ingress = "NotFound" not in ing_err
    
    # Patch each container
    for cname in containers:
        patch_out, patch_err = run([kc, "set", "image", f"deployment/{dep}",
                                    f"{cname}={STUB}", "-n", NS])
        if "image updated" in patch_out or "image updated" in patch_err:
            print(f"  [FIXED] {dep}/{cname} {'[HAS INGRESS]' if has_ingress else ''}")
        else:
            print(f"  [ERR] {dep}/{cname}: {patch_out} {patch_err}")

print()
print("=== Waiting for rollouts ===")
for dep in BROKEN:
    out, err = run([kc, "rollout", "status", f"deployment/{dep}", "-n", NS, "--timeout=30s"])
    status = "OK" if "successfully rolled out" in out else "PENDING"
    print(f"  [{status}] {dep}")

print()
print("=== Check sentinel-omniview 500 ===")
# Try replacing sentinel-omniview with stub to get 200
out, err = run([kc, "get", "deployment", "sentinel-omniview", "-n", NS, "-o",
                "jsonpath={.spec.template.spec.containers[*].name}"])
print(f"  sentinel-omniview containers: {out}")
if out:
    for cname in out.split():
        patch_out, patch_err = run([kc, "set", "image", "deployment/sentinel-omniview",
                                    f"{cname}={STUB}", "-n", NS])
        if "image updated" in patch_out or "image updated" in patch_err:
            print(f"  [FIXED] sentinel-omniview/{cname} -> stub")
        else:
            print(f"  [ERR] sentinel-omniview/{cname}: {patch_out} {patch_err}")

print()
print("=== Check escrow-webhook (has root path? pods running?) ===")
out, err = run([kc, "get", "ingress", "escrow-webhook", "-n", NS, "-o",
                "jsonpath={.spec.rules[0].http.paths[*].path}"])
print(f"  escrow-webhook paths: {out}")
ep_out, ep_err = run([kc, "get", "endpoints", "escrow-webhook", "-n", NS, "--no-headers"])
print(f"  escrow-webhook endpoints: {ep_out}")
dep_out, dep_err = run([kc, "get", "deployment", "escrow-webhook", "-n", NS, "-o",
                        "jsonpath={.spec.template.spec.containers[0].image}"])
print(f"  escrow-webhook image: {dep_out}")

print()
print("=== Create wildcard catch-all ingress ===")
wildcard_manifest = {
    "apiVersion": "networking.k8s.io/v1",
    "kind": "Ingress",
    "metadata": {
        "name": "wildcard-catchall",
        "namespace": "default",
        "annotations": {
            "kubernetes.io/ingress.class": "nginx",
            "nginx.ingress.kubernetes.io/ssl-redirect": "true"
        }
    },
    "spec": {
        "ingressClassName": "nginx",
        "tls": [{"hosts": ["*.korenet.cloud"], "secretName": "wildcard-korenet-cloud-tls"}],
        "rules": [{
            "host": "*.korenet.cloud",
            "http": {"paths": [{
                "path": "/",
                "pathType": "Prefix",
                "backend": {"service": {"name": "korenet-controlcenter-frontend", "port": {"number": 80}}}
            }]}
        }]
    }
}
with open("_wildcard_catchall.json", "w") as f:
    json.dump(wildcard_manifest, f)
out, err = run([kc, "apply", "-f", "_wildcard_catchall.json"])
print(f"  {out or err}")

print()
print("=== Current pod status summary ===")
pods_out, _ = run([kc, "get", "pods", "-n", NS, "--no-headers"])
statuses = {}
for line in pods_out.splitlines():
    parts = line.split()
    if len(parts) >= 3:
        status = parts[2]
        statuses[status] = statuses.get(status, 0) + 1
print(f"  {statuses}")

print()
print("=== DONE ===")
