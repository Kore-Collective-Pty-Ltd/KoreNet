"""
Create missing stub deployments + services + ingresses for 404 hosts.
Also fixes real-service targetPort mismatches for non-stub 502s.
"""

import json, subprocess, sys

STUB_IMAGE = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"
TLS_SECRET = "wildcard-korenet-cloud-tls"
CLUSTER_ISSUER = "letsencrypt-prod"

# These hosts returned 404 - need ingress + stub
MISSING_HOSTS = [
    "accounts-orchestrator-grpc.korenet.cloud",
    "bank-onboarding.korenet.cloud",
    "etherscan.korenet.cloud",
    "genesis-grpc.korenet.cloud",
    "genesis.korenet.cloud",
    "msteams.korenet.cloud",
    "orchestrator.korenet.cloud",
    "sentinel-grpc.korenet.cloud",
    "transactionmonitor.korenet.cloud",
]

def kube_json(cmd, ns=None):
    base = ["kubectl.exe"]
    if ns:
        base += ["-n", ns]
    r = subprocess.run(base + cmd + ["-o", "json"], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    try:
        return json.loads(r.stdout)
    except:
        return None

def kube_apply(obj, ns="default"):
    r = subprocess.run(
        ["kubectl.exe", "-n", ns, "apply", "-f", "-"],
        input=json.dumps(obj), capture_output=True, text=True
    )
    return r.returncode == 0, r.stdout.strip() or r.stderr.strip()

def host_exists_in_ingresses(host, ingresses_all):
    for ing in ingresses_all:
        for rule in ing.get("spec", {}).get("rules", []) or []:
            if rule.get("host") == host:
                return True
    return False

# Load all ingresses from both namespaces
print("[*] Loading ingresses...")
all_ingresses = []
for ns in ["default", "korenet"]:
    data = kube_json(["get", "ingress", "--all-namespaces=false"], ns=ns)
    if data:
        all_ingresses += data.get("items", [])
print(f"  {len(all_ingresses)} ingresses loaded")

# Load all deployments + services
print("[*] Loading deployments...")
all_deployments = {}
for ns in ["default", "korenet"]:
    data = kube_json(["get", "deployment", "--all-namespaces=false"], ns=ns)
    if data:
        for item in data.get("items", []):
            all_deployments[(item["metadata"]["name"], ns)] = item

print("[*] Loading services...")
all_services = {}
for ns in ["default", "korenet"]:
    data = kube_json(["get", "service", "--all-namespaces=false"], ns=ns)
    if data:
        for item in data.get("items", []):
            all_services[(item["metadata"]["name"], ns)] = item

created_deploys = 0
created_svcs = 0
created_ingresses = 0
errors = 0

for host in MISSING_HOSTS:
    # Check if host already has an ingress
    if host_exists_in_ingresses(host, all_ingresses):
        print(f"[SKIP] {host} already has ingress rule")
        continue

    subdomain = host.split(".")[0]
    ns = "default"
    print(f"\n[{host}] subdomain={subdomain}")

    # Ensure deployment exists
    if (subdomain, ns) not in all_deployments:
        print(f"  Creating stub deployment {subdomain}")
        deploy = {
            "apiVersion": "apps/v1",
            "kind": "Deployment",
            "metadata": {"name": subdomain, "namespace": ns},
            "spec": {
                "replicas": 1,
                "selector": {"matchLabels": {"app": subdomain}},
                "template": {
                    "metadata": {"labels": {"app": subdomain}},
                    "spec": {
                        "containers": [{
                            "name": subdomain,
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
        ok, msg = kube_apply(deploy, ns)
        if ok:
            print(f"  Created deployment {subdomain}")
            created_deploys += 1
        else:
            print(f"  ERROR creating deployment: {msg}")
            errors += 1
    else:
        print(f"  Deployment {subdomain} exists")

    # Ensure service exists
    if (subdomain, ns) not in all_services:
        print(f"  Creating service {subdomain}")
        svc = {
            "apiVersion": "v1",
            "kind": "Service",
            "metadata": {"name": subdomain, "namespace": ns},
            "spec": {
                "selector": {"app": subdomain},
                "ports": [{"protocol": "TCP", "port": 80, "targetPort": 8080}],
            }
        }
        ok, msg = kube_apply(svc, ns)
        if ok:
            print(f"  Created service {subdomain}")
            created_svcs += 1
        else:
            print(f"  ERROR creating service: {msg}")
            errors += 1
    else:
        # Verify targetPort
        svc_obj = all_services[(subdomain, ns)]
        ports = svc_obj.get("spec", {}).get("ports", []) or []
        for p in ports:
            tp = p.get("targetPort")
            if str(tp) not in ("8080", "http"):
                patch = {"spec": {"ports": [{"protocol": "TCP", "port": p.get("port", 80), "targetPort": 8080}]}}
                r = subprocess.run(
                    ["kubectl.exe", "-n", ns, "patch", "service", subdomain,
                     "--type=merge", "-p", json.dumps(patch)],
                    capture_output=True, text=True
                )
                if r.returncode == 0:
                    print(f"  Patched service {subdomain} targetPort {tp} -> 8080")
                else:
                    print(f"  ERROR patching service: {r.stderr.strip()}")

    # Create ingress
    print(f"  Creating ingress for {host}")
    ing = {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "Ingress",
        "metadata": {
            "name": subdomain,
            "namespace": ns,
            "annotations": {
                "kubernetes.io/ingress.class": "nginx",
                "nginx.ingress.kubernetes.io/ssl-redirect": "true",
            }
        },
        "spec": {
            "ingressClassName": "nginx",
            "tls": [{"hosts": [host], "secretName": TLS_SECRET}],
            "rules": [{
                "host": host,
                "http": {
                    "paths": [{
                        "path": "/",
                        "pathType": "Prefix",
                        "backend": {
                            "service": {
                                "name": subdomain,
                                "port": {"number": 80}
                            }
                        }
                    }]
                }
            }]
        }
    }
    ok, msg = kube_apply(ing, ns)
    if ok:
        print(f"  Created ingress {subdomain} -> {host}")
        created_ingresses += 1
    else:
        print(f"  ERROR creating ingress: {msg}")
        errors += 1

print(f"\n[*] Summary: {created_ingresses} ingresses created, {created_deploys} deployments created, {created_svcs} services created, {errors} errors")
