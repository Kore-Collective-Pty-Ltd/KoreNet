#!/usr/bin/env python3
"""
Scan default namespace deployments for stub/wrong images causing 502s.
Match against probe failures to determine actual vs expected images.
"""
import subprocess, json, sys

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"

def run_json(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except:
        return None

print("[*] Loading deployments...")
data = run_json([KUBECTL, "get", "deployments", "-n", "default", "-o", "json"])
if not data:
    sys.exit(1)

# Known stub images
STUB_IMAGES = [
    "korenet/controlcenter:",  # used for wrong deployments
    "nginx:",
    "korenetsacr.azurecr.io/korenet/controlcenter:",  # controlcenter used for everything
]

wrong_image = []
for d in data["items"]:
    name = d["metadata"]["name"]
    containers = d.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
    for c in containers:
        img = c.get("image", "")
        is_stub = any(stub in img for stub in STUB_IMAGES)
        if is_stub and "controlcenter" not in name and "cc-ui" not in name and "cc-frontend" not in name:
            wrong_image.append({"name": name, "image": img, "container": c["name"]})

print(f"[*] Deployments with stub/wrong images: {len(wrong_image)}")
print()

# Cross-reference with 502 failures list
failures_502 = [
    "accounts-orchestrator", "bel", "benjii-frontend", "cardorchestrator",
    "cc-ui", "cryptohostservice", "diagnostics", "dlt", 
    "enterprise-orchestration", "exchangeliquidity", "extensions", "frontend",
    "genesisblock07", "globalmesh-dashboard", "integrations", "itt-dashboard",
    "jpm-callback", "jpm-gateway", "jpm-ledger-oracle", "jpm-liquidity",
    "jpm-regulator", "jpm-simulator", "jpm-visibility", "kcsa", "kore-orch",
    "korecardgateway", "koreglobal", "korenow", "korevirtualcardmanager",
    "ledger-layers", "licksovereign", "m1tokendeployment", "mlg-anomaly",
    "moneysupply", "orchestration", "reconcile", "reconciliation-cron",
    "s2siban", "sa-visibility", "sentinel-live-monitor", "sentinel-persona",
    "slt", "stablecoin", "validation", "accounts-orchestrator",
]

print("=== 502 failing hosts and their deployment images ===")
for fail_svc in sorted(set(failures_502)):
    # Find deployment in default ns
    for d in data["items"]:
        name = d["metadata"]["name"]
        if fail_svc in name:
            containers = d.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
            img = containers[0].get("image", "?") if containers else "?"
            # Check pod readiness
            print(f"  {name}: {img}")
            break

print()
print("=== All controlcenter/stub-image wrong deployments ===")
for w in wrong_image:
    print(f"  {w['name']}: {w['image']}")
