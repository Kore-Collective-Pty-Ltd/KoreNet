"""Fix named-port ingresses by getting their full JSON, patching in memory, and applying."""
import subprocess, json, os, tempfile

KUBECTL = "C:/Users/BryanMaiden/kubectl.exe"

def kubectl_json(*args):
    r = subprocess.run([KUBECTL] + list(args), capture_output=True, text=True)
    return r.stdout, r.stderr, r.returncode

def fix_named_ports(ing_name, ns, name_to_num):
    """Convert port.name references to port.number in an ingress."""
    out, err, rc = kubectl_json("get", "ingress", ing_name, "-n", ns, "-o", "json")
    if rc != 0:
        print(f"[ERR] get {ing_name}: {err.strip()[:80]}")
        return False
    ing = json.loads(out)
    changed = 0
    for ri, rule in enumerate(ing.get("spec", {}).get("rules", [])):
        for pi, path in enumerate(rule.get("http", {}).get("paths", [])):
            port_obj = path.get("backend", {}).get("service", {}).get("port", {})
            name = port_obj.get("name")
            if name and name in name_to_num:
                path["backend"]["service"]["port"] = {"number": name_to_num[name]}
                print(f"  [{ing_name}] rule[{ri}] {name} -> {name_to_num[name]}")
                changed += 1
    if not changed:
        print(f"  [SKIP] {ing_name}: no changes")
        return True

    # Remove managed fields to allow apply
    ing.pop("metadata", {}).pop("managedFields", None)
    if "managedFields" in ing.get("metadata", {}):
        del ing["metadata"]["managedFields"]
    meta = ing.get("metadata", {})
    for k in ["resourceVersion", "uid", "creationTimestamp", "generation", "managedFields"]:
        meta.pop(k, None)

    # Write to temp file and apply
    tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
    json.dump(ing, tmp)
    tmp.close()
    try:
        out2, err2, rc2 = kubectl_json("apply", "-f", tmp.name)
        if rc2 == 0:
            print(f"  [OK] {ing_name} applied")
            return True
        else:
            # Try replace instead
            out3, err3, rc3 = kubectl_json("replace", "-f", tmp.name)
            if rc3 == 0:
                print(f"  [OK] {ing_name} replaced")
                return True
            print(f"  [ERR] {ing_name} apply: {err2.strip()[:100]}")
            print(f"  [ERR] {ing_name} replace: {err3.strip()[:100]}")
            return False
    finally:
        os.unlink(tmp.name)

def create_ingress_and_service(host, svc_port=80):
    """Create a stub service and ingress for a missing host."""
    # Create service
    svc = {
        "apiVersion": "v1",
        "kind": "Service",
        "metadata": {"name": host, "namespace": "default"},
        "spec": {
            "selector": {"app": host},
            "ports": [{"port": svc_port, "targetPort": 8080, "protocol": "TCP"}]
        }
    }
    tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
    json.dump(svc, tmp)
    tmp.close()
    out, err, rc = kubectl_json("apply", "-f", tmp.name)
    os.unlink(tmp.name)
    if rc == 0:
        print(f"  [OK] Service {host} created/updated")
    else:
        print(f"  [WARN] Service {host}: {err.strip()[:80]}")

    # Create ingress
    ing = {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "Ingress",
        "metadata": {
            "name": host,
            "namespace": "default",
            "annotations": {
                "kubernetes.io/ingress.class": "nginx",
                "cert-manager.io/cluster-issuer": "letsencrypt-prod",
                "nginx.ingress.kubernetes.io/ssl-redirect": "true"
            }
        },
        "spec": {
            "ingressClassName": "nginx",
            "tls": [{"hosts": [f"{host}.korenet.cloud"], "secretName": "wildcard-korenet-cloud-tls"}],
            "rules": [{
                "host": f"{host}.korenet.cloud",
                "http": {"paths": [{
                    "path": "/",
                    "pathType": "Prefix",
                    "backend": {"service": {"name": host, "port": {"number": svc_port}}}
                }]}
            }]
        }
    }
    tmp2 = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
    json.dump(ing, tmp2)
    tmp2.close()
    out2, err2, rc2 = kubectl_json("apply", "-f", tmp2.name)
    os.unlink(tmp2.name)
    if rc2 == 0:
        print(f"  [OK] Ingress {host}.korenet.cloud created/updated")
    else:
        print(f"  [ERR] Ingress {host}: {err2.strip()[:80]}")

print("=== Fix named-port ingresses ===")
fix_named_ports("korenet-fabric-data", "default", {"http": 5001, "grpc": 5001})
fix_named_ports("korenet-kore-reconcile", "default", {"http": 8080, "grpc": 8080})
fix_named_ports("korenet-koreone-card-issuance", "default", {"http": 80, "grpc": 80})
fix_named_ports("korenet-koreone-card-issuance-grpc", "default", {"http": 80, "grpc": 80})

print()
print("=== Create missing ingresses ===")

for host in ["etherscan", "msteams", "orchestrator"]:
    out, err, rc = kubectl_json("get", "ingress", host, "-n", "default", "--no-headers")
    if rc != 0 or not out.strip():
        print(f"  Creating {host}...")
        create_ingress_and_service(host)
    else:
        print(f"  [EXISTS] {host}")

print()
print("=== Check sentinel-omniview (500) ===")
out, err, rc = kubectl_json("get", "ingress", "sentinel-omniview", "-n", "default", "-o",
    "jsonpath={.spec.rules[0].host}|{.spec.rules[0].http.paths[0].backend.service.name}:{.spec.rules[0].http.paths[0].backend.service.port.number}")
print(f"  ingress: {out.strip()}")
ep_out, _, ep_rc = kubectl_json("get", "endpoints", "sentinel-omniview", "-n", "default", "--no-headers")
print(f"  endpoints: {ep_out.strip()}")
# Check pods
pods_out, _, pods_rc = kubectl_json("get", "pods", "-n", "default", "-l", "app=sentinel-omniview", "--no-headers")
print(f"  pods: {pods_out.strip()[:200]}")

print()
print("=== Check remaining 503 pods (not running) ===")
out, _, _ = kubectl_json("get", "pods", "-n", "default", "--field-selector=status.phase!=Running", "--no-headers")
lines = [l for l in out.strip().split("\n") if l]
print(f"  Non-running pods: {len(lines)}")
if lines:
    for l in lines[:5]:
        print(f"    {l}")
    if len(lines) > 5:
        print(f"    ... and {len(lines)-5} more")

print()
print("=== DONE ===")
