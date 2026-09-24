#!/usr/bin/env python3
"""Fix ingresses with missing service backends:
1. For services with korenet- prefixed equivalents: patch ingress to use korenet- name
2. For services with no equivalent: create a stub ClusterIP service pointing to controlcenter
"""
import subprocess, json

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"
CONTROLCENTER_IMAGE = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()

# Services that have korenet- prefixed equivalents -> patch ingress
ALIAS_MAP = {
    "activation": "korenet-activation",
    "atomic-settlement-service": "korenet-atomic-settlement-service",
    "benjii-allocation": "korenet-benjii-allocation",
    "benjii-commandcenter": "korenet-benjii-commandcenter",
    "binance": "korenet-binance",
    "bridge-deployment": "korenet-bridge-deployment",
    "chain-deployment": "korenet-chain-deployment",
    "financialdataproviders": "korenet-financialdataproviders",
    "flashloan-service": "korenet-flashloan-service",
    "ifich": "korenet-ifich",
    "kesf": "korenet-kesf",
    "korechain-orchestration": "korenet-korechain-orchestration",
    "korenext": "korenet-korenext",
    "korepaymentmirror": "korenet-korepaymentmirror",
    "koretradex": "korenet-koretradex",
    "kraken": "korenet-kraken",
    "messagingrail-adapters": "korenet-messagingrail-adapters",
    "nft": "korenet-nft",
    "okx": "korenet-okx",
    "paylocksx": "korenet-paylocksx",
    "paymentdiagnostics": "korenet-paymentdiagnostics",
    "posting": "korenet-posting",
    "quantumhandshake": "korenet-quantumhandshake",
    "rails": "korenet-rails",
    "satellitemesh": "korenet-satellitemesh",
    "settlement-clearing": "korenet-settlement-clearing",
    "smart-contract-deployment": "korenet-smart-contract-deployment",
    "sovereign-escrow": "korenet-sovereign-escrow",
    "supersonic": "korenet-supersonic",
    "togglemanagement": "korenet-togglemanagement",
    "token-launch": "korenet-token-launch",
    "usa": "korenet-usa",
}

# Services with no equivalent - need stub deployment + service
STUB_NAMES = [
    "admin-backend", "btc", "corridor", "flashloan", "gadget", "isdo",
    "keymanager", "korehq-backend", "ledger-truth-grpc", "nodes", "nostro",
    "nts", "reconciliation", "regulatory", "stripe-injector", "testnet-rpc",
    "toggle", "uma-grpc", "vaults"
]

# Step 1: Get all ingresses in default namespace
print("[*] Loading ingresses...")
rc, out, err = run([KUBECTL, "get", "ingress", "-n", "default", "-o", "json"])
ingresses = json.loads(out)["items"]
print(f"  {len(ingresses)} ingresses loaded")

# Step 2: Patch ingresses that reference aliasable services
print("\n[*] Patching ingresses to use korenet- aliases...")
patched_ing = 0
skipped_ing = 0

for ing in ingresses:
    ing_name = ing["metadata"]["name"]
    rules = ing.get("spec", {}).get("rules", [])
    
    patched = False
    for rule_idx, rule in enumerate(rules):
        paths = rule.get("http", {}).get("paths", [])
        for path_idx, path in enumerate(paths):
            backend_svc = path.get("backend", {}).get("service", {}).get("name", "")
            if backend_svc in ALIAS_MAP:
                new_name = ALIAS_MAP[backend_svc]
                patch = json.dumps([{
                    "op": "replace",
                    "path": f"/spec/rules/{rule_idx}/http/paths/{path_idx}/backend/service/name",
                    "value": new_name
                }])
                rc, out2, err2 = run([KUBECTL, "patch", "ingress", ing_name, "-n", "default",
                                      "--type=json", f"--patch={patch}"])
                if rc == 0:
                    print(f"  PATCHED ingress {ing_name}: {backend_svc} -> {new_name}")
                    patched = True
                    patched_ing += 1
                else:
                    print(f"  FAILED ingress {ing_name}: {err2[:80]}")
                break
        if patched:
            break
    if not patched:
        skipped_ing += 1

print(f"  Ingress patches: {patched_ing} patched, {skipped_ing} skipped")

# Step 3: Create stub deployments + services for names with no equivalent
print("\n[*] Creating stub deployments and services for remaining missing backends...")
# Get existing deployments and services
rc, out, _ = run([KUBECTL, "get", "deploy", "-n", "default", "--no-headers",
                  "-o", "custom-columns=NAME:.metadata.name"])
existing_deploys = set(out.splitlines())
rc, out, _ = run([KUBECTL, "get", "svc", "-n", "default", "--no-headers",
                  "-o", "custom-columns=NAME:.metadata.name"])
existing_svcs = set(out.splitlines())

created_deploy = 0
created_svc = 0
skipped_stub = 0

for name in STUB_NAMES:
    # Create deployment if not exists
    if name not in existing_deploys:
        deploy_manifest = {
            "apiVersion": "apps/v1",
            "kind": "Deployment",
            "metadata": {"name": name, "namespace": "default"},
            "spec": {
                "replicas": 1,
                "selector": {"matchLabels": {"app": name}},
                "template": {
                    "metadata": {"labels": {"app": name}},
                    "spec": {
                        "containers": [{
                            "name": name,
                            "image": CONTROLCENTER_IMAGE,
                            "ports": [{"containerPort": 8080, "protocol": "TCP"}]
                        }]
                    }
                }
            }
        }
        manifest_str = json.dumps(deploy_manifest)
        r = subprocess.run([KUBECTL, "apply", "-f", "-", "--namespace=default"],
                           input=manifest_str, capture_output=True, text=True)
        if r.returncode == 0:
            print(f"  CREATED deploy: {name}")
            created_deploy += 1
        else:
            print(f"  FAILED deploy {name}: {r.stderr[:80]}")
    else:
        skipped_stub += 1

    # Create service if not exists
    if name not in existing_svcs:
        svc_manifest = {
            "apiVersion": "v1",
            "kind": "Service",
            "metadata": {"name": name, "namespace": "default"},
            "spec": {
                "selector": {"app": name},
                "ports": [{"name": "http", "port": 80, "targetPort": 8080, "protocol": "TCP"}],
                "type": "ClusterIP"
            }
        }
        manifest_str = json.dumps(svc_manifest)
        r = subprocess.run([KUBECTL, "apply", "-f", "-", "--namespace=default"],
                           input=manifest_str, capture_output=True, text=True)
        if r.returncode == 0:
            print(f"  CREATED svc: {name}")
            created_svc += 1
        else:
            print(f"  FAILED svc {name}: {r.stderr[:80]}")

print(f"\n[*] Results: {patched_ing} ingresses patched, {created_deploy} deployments created, {created_svc} services created")
print("DONE")
