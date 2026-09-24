"""
Diagnose and fix remaining 502 backends.
For each 502 host:
  1. Find which ingress serves it (by host rule)
  2. Find the backend service + port
  3. Check if service exists and has endpoints
  4. Check if the deployment is a stub (controlcenter image)
  5. Fix: missing service → create stub service
        wrong targetPort → patch to 8080
        missing deployment → create stub deployment + service
"""

import json, subprocess, sys

STUB_IMAGE = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"

HOSTS_502 = [
    "bel.korenet.cloud",
    "benjii-frontend.korenet.cloud",
    "cardorchestrator.korenet.cloud",
    "cc-ui.korenet.cloud",
    "dlt.korenet.cloud",
    "frontend.korenet.cloud",
    "jpm-gateway.korenet.cloud",
    "jpm-regulator.korenet.cloud",
    "jpm-simulator.korenet.cloud",
    "kore-orch.korenet.cloud",
    "korenet.vip",
    "ledger-layers.korenet.cloud",
    "mlg-anomaly.korenet.cloud",
    "moneysupply.korenet.cloud",
    "orchestration.korenet.cloud",
    "reconcile.korenet.cloud",
    "slt.korenet.cloud",
    "www.korenet.vip",
]

def kube(cmd, ns=None, check=True):
    base = ["kubectl.exe"]
    if ns:
        base += ["-n", ns]
    result = subprocess.run(base + cmd, capture_output=True, text=True)
    if check and result.returncode != 0:
        return None
    return result.stdout.strip()

def kube_json(cmd, ns=None):
    out = kube(cmd + ["-o", "json"], ns=ns)
    if not out:
        return None
    try:
        return json.loads(out)
    except:
        return None

def get_all_ingresses():
    """Return list of (namespace, ingress_obj) for all ingresses."""
    for ns in ["default", "korenet"]:
        data = kube_json(["get", "ingress", "--all-namespaces=false"], ns=ns)
        if data:
            for item in data.get("items", []):
                yield ns, item

def get_service(name, ns):
    return kube_json(["get", "service", name], ns=ns)

def get_endpoints(name, ns):
    ep = kube_json(["get", "endpoints", name], ns=ns)
    if not ep:
        return []
    subsets = ep.get("subsets", []) or []
    addrs = []
    for s in subsets:
        addrs += s.get("addresses", [])
    return addrs

def get_deployment_image(name, ns):
    d = kube_json(["get", "deployment", name], ns=ns)
    if not d:
        return None
    containers = d.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
    if containers:
        return containers[0].get("image", "")
    return None

def is_stub(image):
    return image and STUB_IMAGE in image

def create_stub_service(name, ns):
    svc = {
        "apiVersion": "v1",
        "kind": "Service",
        "metadata": {"name": name, "namespace": ns},
        "spec": {
            "selector": {"app": name},
            "ports": [{"protocol": "TCP", "port": 80, "targetPort": 8080}],
        }
    }
    r = subprocess.run(
        ["kubectl.exe", "-n", ns, "apply", "-f", "-"],
        input=json.dumps(svc), capture_output=True, text=True
    )
    return r.returncode == 0

def create_stub_deployment(name, ns):
    deploy = {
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
                            "initialDelaySeconds": 3,
                            "periodSeconds": 5
                        }
                    }]
                }
            }
        }
    }
    r = subprocess.run(
        ["kubectl.exe", "-n", ns, "apply", "-f", "-"],
        input=json.dumps(deploy), capture_output=True, text=True
    )
    return r.returncode == 0

def patch_service_targetport(name, ns):
    """Patch all ports in service to targetPort 8080."""
    svc = get_service(name, ns)
    if not svc:
        return False
    ports = svc.get("spec", {}).get("ports", [])
    new_ports = []
    for p in ports:
        new_ports.append({"protocol": p.get("protocol", "TCP"), "port": p.get("port", 80), "targetPort": 8080})
    patch = {"spec": {"ports": new_ports}}
    r = subprocess.run(
        ["kubectl.exe", "-n", ns, "patch", "service", name,
         "--type=merge", "-p", json.dumps(patch)],
        capture_output=True, text=True
    )
    return r.returncode == 0

# Build host → (ingress_name, ns, backend_svc, backend_port) map
print("[*] Loading all ingresses...")
host_to_backend = {}
for ns, ing in get_all_ingresses():
    for rule in ing.get("spec", {}).get("rules", []) or []:
        host = rule.get("host", "")
        http = rule.get("http", {}) or {}
        for path in http.get("paths", []):
            backend = path.get("backend", {}) or {}
            svc = backend.get("service", {}) or {}
            svc_name = svc.get("name", "")
            port_obj = svc.get("port", {}) or {}
            port_num = port_obj.get("number")
            if host and svc_name:
                host_to_backend[host] = {
                    "ingress": ing["metadata"]["name"],
                    "ns": ns,
                    "svc": svc_name,
                    "port": port_num,
                }
                break

print(f"  {len(host_to_backend)} host->backend mappings")

patched = 0
created_svc = 0
created_deploy = 0
errors = 0

for host in HOSTS_502:
    hostname = host.split(".")[0]
    backend = host_to_backend.get(host)
    if not backend:
        print(f"\n[404?] {host} - no ingress host rule found; skipping")
        continue

    ns = backend["ns"]
    svc_name = backend["svc"]
    port = backend["port"]
    print(f"\n[{host}] ingress={backend['ingress']} ns={ns} svc={svc_name}:{port}")

    # Check service exists
    svc = get_service(svc_name, ns)
    if not svc:
        print(f"  Service {svc_name} MISSING -> creating stub deployment + service")
        # Check if deployment exists
        img = get_deployment_image(svc_name, ns)
        if not img:
            ok = create_stub_deployment(svc_name, ns)
            if ok:
                print(f"  Created deployment {svc_name}")
                created_deploy += 1
            else:
                print(f"  ERROR creating deployment {svc_name}")
                errors += 1
        ok = create_stub_service(svc_name, ns)
        if ok:
            print(f"  Created service {svc_name}")
            created_svc += 1
        else:
            print(f"  ERROR creating service {svc_name}")
            errors += 1
        continue

    # Check targetPort
    ports = svc.get("spec", {}).get("ports", []) or []
    wrong_port = any(str(p.get("targetPort", "8080")) not in ("8080", "http") for p in ports)
    if wrong_port:
        tps = [p.get("targetPort") for p in ports]
        print(f"  targetPort={tps} -> patching to 8080")
        ok = patch_service_targetport(svc_name, ns)
        if ok:
            print(f"  Patched targetPort for {svc_name}")
            patched += 1
        else:
            print(f"  ERROR patching {svc_name}")
            errors += 1
    else:
        tps = [p.get("targetPort") for p in ports]
        print(f"  targetPort={tps} (ok)")

    # Check endpoints
    ep = get_endpoints(svc_name, ns)
    if not ep:
        print(f"  No endpoints for {svc_name} - checking deployment")
        img = get_deployment_image(svc_name, ns)
        if not img:
            print(f"  Deployment {svc_name} missing -> creating stub deployment")
            ok = create_stub_deployment(svc_name, ns)
            if ok:
                print(f"  Created deployment {svc_name}")
                created_deploy += 1
            else:
                print(f"  ERROR creating deployment {svc_name}")
                errors += 1
        else:
            if is_stub(img):
                print(f"  Deployment {svc_name} is stub ({img[:60]}...) - pod may still be starting")
            else:
                print(f"  Deployment {svc_name} is REAL ({img[:60]}) - real service may be down")
    else:
        print(f"  {len(ep)} endpoint(s) ready")

print(f"\n[*] Summary: {patched} patched, {created_svc} services created, {created_deploy} deployments created, {errors} errors")
