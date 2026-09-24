"""Fix invalid ingresses that use port.name instead of port.number, and create missing ingresses."""
import subprocess, json

KUBECTL = "C:/Users/BryanMaiden/kubectl.exe"

def kubectl(*args, input_data=None):
    result = subprocess.run([KUBECTL] + list(args), capture_output=True, text=True, input=input_data)
    return result.stdout, result.stderr, result.returncode

def patch_ingress_named_port_to_numeric(ing_name, ns, rule_idx, path_idx, numeric_port):
    """Replace a named port reference with a numeric port number."""
    # Use merge patch to set the whole port object to just number
    out, err, rc = kubectl("get", "ingress", ing_name, "-n", ns, "-o", "json")
    if rc != 0:
        print(f"  [ERR] get {ing_name}: {err.strip()[:80]}")
        return

    ing = json.loads(out)
    rules = ing["spec"]["rules"]
    rule = rules[rule_idx]
    path = rule["http"]["paths"][path_idx]
    path["backend"]["service"]["port"] = {"number": numeric_port}

    # Apply full replacement via apply
    patch_body = json.dumps({"spec": ing["spec"]})
    out2, err2, rc2 = kubectl("patch", "ingress", ing_name, "-n", ns, "--type=merge", f"-p={patch_body}")
    if rc2 == 0:
        print(f"  [OK] {ing_name} rule[{rule_idx}].path[{path_idx}] port -> {numeric_port}")
    else:
        print(f"  [ERR] {ing_name}: {err2.strip()[:120]}")

def fix_all_named_ports_in_ingress(ing_name, ns, port_map):
    """port_map: {port_name: numeric_port}"""
    out, err, rc = kubectl("get", "ingress", ing_name, "-n", ns, "-o", "json")
    if rc != 0:
        print(f"  [ERR] get {ing_name}: {err.strip()[:80]}")
        return

    ing = json.loads(out)
    changed = False
    for ri, rule in enumerate(ing.get("spec", {}).get("rules", [])):
        for pi, path in enumerate(rule.get("http", {}).get("paths", [])):
            be = path.get("backend", {}).get("service", {})
            port_obj = be.get("port", {})
            port_name = port_obj.get("name")
            if port_name and port_name in port_map:
                numeric = port_map[port_name]
                path["backend"]["service"]["port"] = {"number": numeric}
                print(f"  [{ing_name}] rule[{ri}].path[{pi}]: named '{port_name}' -> {numeric}")
                changed = True

    if not changed:
        print(f"  [SKIP] {ing_name}: no named ports found")
        return

    patch_body = json.dumps({"spec": ing["spec"]})
    out2, err2, rc2 = kubectl("patch", "ingress", ing_name, "-n", ns, "--type=merge", f"-p={patch_body}")
    if rc2 == 0:
        print(f"  [OK] {ing_name} patched successfully")
    else:
        print(f"  [ERR] {ing_name}: {err2.strip()[:120]}")

print("=== Fix named-port ingresses ===")

# korenet-fabric-data: grpc -> use 8080 (stub http port is 5001, but all stubs serve on 8080 targetPort)
# Service ports: http=5001->8080, grpc=50051->8080
# Ingress uses 'grpc' named port -> should use numeric port 5001 for HTTP traffic (or 50051 for grpc)
# For HTTP stub, use port 5001 (http port)
fix_all_named_ports_in_ingress("korenet-fabric-data", "default", {"http": 5001, "grpc": 5001})

# korenet-kore-reconcile: http -> 8080
fix_all_named_ports_in_ingress("korenet-kore-reconcile", "default", {"http": 8080, "grpc": 8080})

# korenet-koreone-card-issuance: http -> 80, grpc -> 80
fix_all_named_ports_in_ingress("korenet-koreone-card-issuance", "default", {"http": 80, "grpc": 80})

# korenet-koreone-card-issuance-grpc
fix_all_named_ports_in_ingress("korenet-koreone-card-issuance-grpc", "default", {"http": 80, "grpc": 80})

print()
print("=== Create missing ingresses for 404 hosts ===")

# Check which of these hosts have no ingress
for host in ["etherscan", "msteams", "orchestrator"]:
    out, err, rc = kubectl("get", "ingress", host, "-n", "default", "--no-headers")
    if rc != 0:
        # Create stub ingress
        # Check if service exists
        out2, err2, rc2 = kubectl("get", "service", host, "-n", "default", "-o",
                                  "jsonpath={.spec.ports[0].port}")
        if rc2 != 0:
            # Service also missing - create both
            print(f"  Creating service and ingress for {host}...")

            # Create service
            svc_manifest = {
                "apiVersion": "v1",
                "kind": "Service",
                "metadata": {"name": host, "namespace": "default"},
                "spec": {
                    "selector": {"app": host},
                    "ports": [{"port": 80, "targetPort": 8080, "protocol": "TCP"}]
                }
            }
            out3, err3, rc3 = kubectl("apply", "-f", "-", input_data=json.dumps(svc_manifest))
            if rc3 == 0:
                print(f"  [OK] Service {host} created")
            else:
                print(f"  [ERR] Service {host}: {err3.strip()[:80]}")
                svc_port = 80
        else:
            svc_port = int(out2.strip()) if out2.strip().isdigit() else 80
            print(f"  Service {host} exists on port {svc_port}")

        # Create ingress
        ing_manifest = {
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
                        "backend": {"service": {"name": host, "port": {"number": 80}}}
                    }]}
                }]
            }
        }
        out4, err4, rc4 = kubectl("apply", "-f", "-", input_data=json.dumps(ing_manifest))
        if rc4 == 0:
            print(f"  [OK] Ingress {host} created")
        else:
            print(f"  [ERR] Ingress {host}: {err4.strip()[:80]}")
    else:
        print(f"  Ingress {host} already exists")

print()
print("=== Check sentinel-omniview (500) ===")
out, err, rc = kubectl("get", "ingress", "sentinel-omniview", "-n", "default", "-o",
                       "jsonpath={.spec.rules[0].host}:{.spec.rules[0].http.paths[0].backend.service.name}:{.spec.rules[0].http.paths[0].backend.service.port.number}")
print(f"  sentinel-omniview ingress: {out.strip()}")
out2, err2, rc2 = kubectl("get", "endpoints", "sentinel-omniview", "-n", "default", "--no-headers")
print(f"  endpoints: {out2.strip()}")
out3, err3, rc3 = kubectl("logs", "-n", "default", "-l", "app=sentinel-omniview", "--tail=5")
if rc3 == 0:
    print(f"  logs: {out3.strip()[:200]}")
else:
    print(f"  logs err: {err3.strip()[:100]}")

print()
print("=== DONE ===")
