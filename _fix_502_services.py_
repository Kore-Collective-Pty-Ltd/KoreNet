#!/usr/bin/env python3
"""
Fix 502 endpoints by patching services to targetPort 8080 (nginx default)
and reverting bad deployment commands.
"""
import subprocess, json

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"

# The 45 x 502 hosts
FAILING_HOSTS = [
    "accounts-orchestrator", "accounts", "bel", "benjii-frontend",
    "cardorchestrator", "cc-ui", "cryptohostservice", "diagnostics",
    "dlt", "enterprise-orchestration", "exchangeliquidity", "extensions",
    "frontend", "genesisblock07", "globalmesh-dashboard", "integrations",
    "itt-dashboard", "jpm-callback", "jpm-gateway", "jpm-ledger-oracle",
    "jpm-liquidity", "jpm-regulator", "jpm-simulator", "jpm-visibility",
    "kcsa", "kore-orch", "korecardgateway", "koreglobal", "korenow",
    "korevirtualcardmanager", "ledger-layers", "licksovereign",
    "m1tokendeployment", "mlg-anomaly", "moneysupply", "orchestration",
    "reconcile", "reconciliation-cron", "s2siban", "sa-visibility",
    "sentinel-live-monitor", "sentinel-persona", "slt", "stablecoin", "validation"
]

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout, r.stderr

def get_json(cmd):
    out, _ = run(cmd)
    try:
        return json.loads(out)
    except:
        return None

# For each failing host, find the ingress backend service in default namespace
print("[*] Loading all ingresses in default namespace...")
ing_data = get_json([KUBECTL, "get", "ingress", "-n", "default", "-o", "json"])
if not ing_data:
    print("ERROR: could not load ingresses")
    exit(1)

# Build map: hostname -> ingress backend service + port
host_to_backend = {}
for ing in ing_data["items"]:
    for rule in ing.get("spec", {}).get("rules", []):
        host = rule.get("host", "")
        for path in rule.get("http", {}).get("paths", []):
            svc = path.get("backend", {}).get("service", {})
            svc_name = svc.get("name", "")
            svc_port = svc.get("port", {}).get("number", 80)
            if host and svc_name:
                subdomain = host.replace(".korenet.cloud", "")
                host_to_backend[subdomain] = (svc_name, svc_port, ing["metadata"]["namespace"])

print(f"[*] Found {len(host_to_backend)} host→backend mappings")

# For each failing host, find its backend and patch it
patched = 0
skipped = 0
failed = 0

for host in FAILING_HOSTS:
    if host not in host_to_backend:
        print(f"  SKIP (no ingress): {host}")
        skipped += 1
        continue
    
    svc_name, ingress_port, ns = host_to_backend[host]
    
    # Get the service
    svc = get_json([KUBECTL, "get", "svc", svc_name, "-n", ns, "-o", "json"])
    if not svc:
        print(f"  SKIP (no svc): {host} -> {svc_name}")
        skipped += 1
        continue
    
    # Check current targetPort
    ports = svc.get("spec", {}).get("ports", [])
    if not ports:
        print(f"  SKIP (no ports): {host} -> {svc_name}")
        skipped += 1
        continue
    
    current_target = ports[0].get("targetPort", 80)
    current_port = ports[0].get("port", 80)
    
    if current_target == 8080 or current_port == 80:
        print(f"  SKIP (already correct): {host} -> {svc_name} port={current_port} target={current_target}")
        skipped += 1
        continue
    
    # Patch service to targetPort 8080 (where nginx actually listens)
    # Build new ports list with targetPort changed to 8080
    new_ports = []
    for p in ports:
        new_p = dict(p)
        if new_p.get("name") == "http" or (new_p.get("port") == current_port and new_p.get("protocol") == "TCP"):
            new_p["targetPort"] = 8080
        new_ports.append(new_p)
    
    patch = json.dumps({"spec": {"ports": new_ports}})
    out, err = run([KUBECTL, "patch", "svc", svc_name, "-n", ns, "--type=merge", f"--patch={patch}"])
    if "patched" in out or "unchanged" in out:
        print(f"  OK (patched svc targetPort→8080): {host} -> {svc_name}")
        patched += 1
    else:
        print(f"  FAIL: {host} -> {svc_name}: {err[:100]}")
        failed += 1
    
    # Also revert the deployment command (remove /bin/bash perl nonsense)
    # Find the deployment with same name or korenet-{name}
    for deploy_name in [svc_name, host, f"korenet-{host}"]:
        dep = get_json([KUBECTL, "get", "deployment", deploy_name, "-n", ns, "-o", "json"])
        if dep:
            containers = dep.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
            if containers and containers[0].get("command"):
                # Remove the bad command - let nginx run naturally
                image = containers[0].get("image", "")
                c_name = containers[0].get("name", deploy_name)
                revert_patch = json.dumps({
                    "spec": {"template": {"spec": {"containers": [{"name": c_name, "image": image, "command": None, "args": None}]}}}
                })
                out2, err2 = run([KUBECTL, "patch", "deployment", deploy_name, "-n", ns, "--type=merge", f"--patch={revert_patch}"])
                if "patched" in out2 or "unchanged" in out2:
                    print(f"    reverted cmd: {deploy_name}")
                else:
                    print(f"    failed to revert cmd: {deploy_name}: {err2[:80]}")
            break

print(f"\n[*] Results: {patched} patched, {failed} failed, {skipped} skipped")
print("DONE")
