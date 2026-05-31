#!/usr/bin/env python3
"""
Fix ingress backend service ports that point to non-8080 ports when the backend
deployment is a controlcenter stub (which only serves port 8080).
Also creates missing stub services for ingresses whose backend service doesn't exist.
"""
import subprocess, json

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"
CONTROLCENTER_IMAGE = "korenetsacr.azurecr.io/korenet/controlcenter"
WILDCARD_TLS_SECRET = "korenet-api-wildcard-tls"

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()

print("[*] Loading stub deployments...")
rc, out, err = run([KUBECTL, "get", "deploy", "-n", "default", "-o", "json"])
deploys = json.loads(out)["items"]
stub_deploy_names = set()
for d in deploys:
    for c in d.get("spec", {}).get("template", {}).get("spec", {}).get("containers", []):
        if CONTROLCENTER_IMAGE in c.get("image", ""):
            stub_deploy_names.add(d["metadata"]["name"])
print(f"  {len(stub_deploy_names)} stub deployments")

print("[*] Loading all services...")
rc, out, err = run([KUBECTL, "get", "svc", "-n", "default", "-o", "json"])
services = json.loads(out)["items"]
svc_names = {s["metadata"]["name"] for s in services}
print(f"  {len(svc_names)} services")

print("[*] Loading all ingresses...")
rc, out, err = run([KUBECTL, "get", "ingress", "-n", "default", "-o", "json"])
ingresses = json.loads(out)["items"]
print(f"  {len(ingresses)} ingresses")

patched_ingress = 0
created_svc = 0
skipped = 0
errors = 0

for ing in ingresses:
    ing_name = ing["metadata"]["name"]
    rules = ing.get("spec", {}).get("rules", [])
    
    for rule_idx, rule in enumerate(rules):
        paths = rule.get("http", {}).get("paths", [])
        for path_idx, path in enumerate(paths):
            backend_svc = path.get("backend", {}).get("service", {})
            svc_name = backend_svc.get("name", "")
            svc_port = backend_svc.get("port", {}).get("number", 0)
            
            # Check if backend deployment is a stub
            if svc_name not in stub_deploy_names:
                continue
            
            # Create missing service if needed
            if svc_name not in svc_names:
                print(f"  Creating missing service for stub [{svc_name}]")
                svc_manifest = {
                    "apiVersion": "v1",
                    "kind": "Service",
                    "metadata": {
                        "name": svc_name,
                        "namespace": "default"
                    },
                    "spec": {
                        "selector": {"app": svc_name},
                        "ports": [
                            {"name": "http", "port": 80, "targetPort": 8080},
                            {"name": "app", "port": 8080, "targetPort": 8080}
                        ]
                    }
                }
                rc, out, err = run([KUBECTL, "apply", "-f", "-", "--stdin=false"])
                # Use apply from stdin instead
                import tempfile, os
                with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
                    json.dump(svc_manifest, f)
                    tmpfile = f.name
                rc, out, err = run([KUBECTL, "apply", "-f", tmpfile])
                os.unlink(tmpfile)
                if rc == 0:
                    svc_names.add(svc_name)
                    created_svc += 1
                else:
                    print(f"    FAILED to create svc [{svc_name}]: {err[:100]}")
                    errors += 1
            
            # Fix backend port if not 8080 or 80
            if svc_port in (0, 8080, 80):
                continue
            
            print(f"  Patching ingress [{ing_name}] rule[{rule_idx}] path[{path_idx}]: port {svc_port} -> 8080")
            patch = [{
                "op": "replace",
                "path": f"/spec/rules/{rule_idx}/http/paths/{path_idx}/backend/service/port/number",
                "value": 8080
            }]
            rc, out, err = run([KUBECTL, "patch", "ingress", ing_name, "-n", "default",
                                "--type=json", f"-p={json.dumps(patch)}"])
            if rc == 0:
                patched_ingress += 1
            else:
                print(f"    FAILED [{ing_name}]: {err[:100]}")
                errors += 1

print(f"\n[*] Results: {patched_ingress} ingresses patched, {created_svc} services created, {skipped} skipped, {errors} errors")
print("DONE")
