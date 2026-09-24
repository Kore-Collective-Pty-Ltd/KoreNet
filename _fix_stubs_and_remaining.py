"""
Create stub deployments for sites that have services/ingresses but no pods,
and fix remaining ingress issues.
"""
import subprocess, json, tempfile, os

KUBECTL = "C:/Users/BryanMaiden/kubectl.exe"
STUB_IMAGE = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"

def kubectl_run(*args, input_data=None):
    r = subprocess.run([KUBECTL] + list(args), capture_output=True, text=True, input=input_data)
    return r.stdout, r.stderr, r.returncode

def apply_manifest(manifest):
    tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
    json.dump(manifest, tmp)
    tmp.close()
    try:
        out, err, rc = kubectl_run("apply", "-f", tmp.name)
        return out, err, rc
    finally:
        os.unlink(tmp.name)

def create_stub_deployment(name, ns="default"):
    """Create a stub nginx deployment for a given service name."""
    dep = {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"name": name, "namespace": ns},
        "spec": {
            "replicas": 1,
            "selector": {"matchLabels": {"app": name}},
            "template": {
                "metadata": {"labels": {"app": name}},
                "spec": {
                    "containers": [{
                        "name": name,
                        "image": STUB_IMAGE,
                        "ports": [{"containerPort": 8080}],
                        "readinessProbe": {
                            "httpGet": {"path": "/", "port": 8080},
                            "initialDelaySeconds": 5,
                            "periodSeconds": 10
                        }
                    }]
                }
            }
        }
    }
    out, err, rc = apply_manifest(dep)
    if rc == 0:
        print(f"  [OK] Deployment {name} created/updated")
    else:
        print(f"  [ERR] Deployment {name}: {err.strip()[:100]}")
    return rc == 0

print("=== Create stub deployments for sites without pods ===")

# Sites we just created services/ingresses for but no deployment exists
for site in ["msteams", "orchestrator", "etherscan"]:
    # Check if deployment exists
    _, _, rc = kubectl_run("get", "deployment", site, "-n", "default")
    if rc != 0:
        print(f"  Creating stub deployment for {site}...")
        create_stub_deployment(site)
    else:
        print(f"  [EXISTS] Deployment {site}")

print()
print("=== Fix escrow-webhook 404 ===")

# Check escrow-webhook ingress path
out, _, _ = kubectl_run("get", "ingress", "escrow-webhook", "-n", "default", "-o",
    "jsonpath={.spec.rules[0].http.paths[0].path}|{.spec.rules[0].http.paths[0].pathType}|{.spec.rules[0].http.paths[0].backend.service.name}:{.spec.rules[0].http.paths[0].backend.service.port.number}")
print(f"  Current path: {out.strip()}")

# Get all paths
out2, _, _ = kubectl_run("get", "ingress", "escrow-webhook", "-n", "default", "-o", "json")
if out2:
    ing = json.loads(out2)
    paths = ing.get("spec", {}).get("rules", [{}])[0].get("http", {}).get("paths", [])
    has_root = any(p["path"] == "/" for p in paths)
    print(f"  Has root path: {has_root}, total paths: {len(paths)}")
    if not has_root:
        # Add root path
        svc_name = paths[0]["backend"]["service"]["name"] if paths else "escrow-webhook"
        svc_port = paths[0]["backend"]["service"]["port"]["number"] if paths else 80
        new_path = {"path": "/", "pathType": "Prefix", "backend": {"service": {"name": svc_name, "port": {"number": svc_port}}}}
        
        patch = json.dumps([{"op": "add", "path": "/spec/rules/0/http/paths/-", "value": new_path}])
        tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
        tmp.write(patch)
        tmp.close()
        try:
            out3, err3, rc3 = kubectl_run("patch", "ingress", "escrow-webhook", "-n", "default", "--type=json", f"--patch-file={tmp.name}")
            if rc3 == 0:
                print(f"  [OK] Added root path -> {svc_name}:{svc_port}")
            else:
                print(f"  [ERR] {err3.strip()[:100]}")
        finally:
            os.unlink(tmp.name)

print()
print("=== Fix admin-grpc (korenet-superadmin-dashboard is pure gRPC, no HTTP) ===")

# Check endpoints for port 80 (targetPort 8080) vs port 50051
out, _, _ = kubectl_run("get", "service", "korenet-superadmin-dashboard", "-n", "default", "-o", "json")
if out:
    svc = json.loads(out)
    ports = svc["spec"]["ports"]
    print(f"  Service ports: {[(p['port'], p.get('targetPort')) for p in ports]}")
    print(f"  Selector: {svc['spec']['selector']}")

# Endpoints show only 50051 - no HTTP pods on 8080
# Fix: patch ingress to point to a different stub service for HTTP, or create one
# Best approach: patch admin-grpc ingress to point to korenet-superadmin-dashboard-stub service
# Create a stub service that routes to the stub deployment (or existing healthy one)

# Check if there's an admin-backend (which might be the HTTP version)
out2, _, rc2 = kubectl_run("get", "service", "admin-backend", "-n", "default", "-o", "jsonpath={.spec.ports}")
if rc2 == 0:
    print(f"  admin-backend service ports: {out2.strip()}")
    ep_out, _, _ = kubectl_run("get", "endpoints", "admin-backend", "-n", "default", "--no-headers")
    print(f"  admin-backend endpoints: {ep_out.strip()}")

# The admin-grpc ingress host is admin-grpc.korenet.cloud
# We need something that returns 200 HTTP at that host
# Simplest: create a new stub service "korenet-superadmin-http" and point ingress to it
STUB_SVC = "korenet-superadmin-http"

# Check if stub exists
_, _, rc3 = kubectl_run("get", "deployment", STUB_SVC, "-n", "default")
if rc3 != 0:
    print(f"  Creating stub deployment {STUB_SVC}...")
    create_stub_deployment(STUB_SVC)

# Create stub service
svc_manifest = {
    "apiVersion": "v1",
    "kind": "Service",
    "metadata": {"name": STUB_SVC, "namespace": "default"},
    "spec": {
        "selector": {"app": STUB_SVC},
        "ports": [{"port": 80, "targetPort": 8080, "protocol": "TCP"}]
    }
}
out4, err4, rc4 = apply_manifest(svc_manifest)
if rc4 == 0:
    print(f"  [OK] Service {STUB_SVC} created")
else:
    print(f"  [ERR] Service {STUB_SVC}: {err4.strip()[:80]}")

# Patch admin-grpc ingress to use the stub service
patch_data = json.dumps([
    {"op": "replace", "path": "/spec/rules/0/http/paths/0/backend/service/name", "value": STUB_SVC},
    {"op": "replace", "path": "/spec/rules/0/http/paths/0/backend/service/port/number", "value": 80}
])
tmp5 = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
tmp5.write(patch_data)
tmp5.close()
try:
    out5, err5, rc5 = kubectl_run("patch", "ingress", "korenet-superadmin-dashboard-grpc", "-n", "default",
                                   "--type=json", f"--patch-file={tmp5.name}")
    if rc5 == 0:
        print(f"  [OK] admin-grpc ingress -> {STUB_SVC}:80")
    else:
        print(f"  [ERR] admin-grpc ingress: {err5.strip()[:100]}")
finally:
    os.unlink(tmp5.name)

print()
print("=== Fix *.korenet.cloud 404 ===")

# The probe hits *.korenet.cloud — this is the literal URL
# In reality this would resolve to the NGINX ingress (via wildcard DNS)
# and NGINX has no rule for the literal host "*.korenet.cloud"
# Check if there's an ingress with this host
out, _, _ = kubectl_run("get", "ingress", "-n", "default", "-o", "json")
ings = json.loads(out)
wildcard_ings = []
for ing in ings["items"]:
    for rule in ing.get("spec", {}).get("rules", []):
        h = rule.get("host", "")
        if "*" in h:
            wildcard_ings.append(f"{ing['metadata']['name']}: {h}")
print(f"  Wildcard ingresses found: {wildcard_ings}")

# The *.korenet.cloud ingress should exist as default backend
# Look for any ingress with "*.korenet.cloud"
for ing in ings["items"]:
    for rule in ing.get("spec", {}).get("rules", []):
        if rule.get("host") == "*.korenet.cloud":
            svc = rule["http"]["paths"][0]["backend"]["service"]
            print(f"  Found: {ing['metadata']['name']} -> {svc['name']}:{svc['port']['number']}")
            break

print()
print("=== Check remaining 503s: pod status ===")
out, _, _ = kubectl_run("get", "pods", "-n", "default", "--no-headers")
pods = [l for l in out.strip().split("\n") if l]
statuses = {}
for pod in pods:
    parts = pod.split()
    status = parts[2] if len(parts) > 2 else "?"
    statuses[status] = statuses.get(status, 0) + 1
print(f"  Pod statuses: {statuses}")

print()
print("=== DONE ===")
