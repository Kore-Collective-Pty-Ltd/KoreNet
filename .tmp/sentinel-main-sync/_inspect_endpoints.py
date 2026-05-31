import subprocess, json

# Check endpoints for degraded services and pod labels
degraded = [
    ("korenet-kore-orch", "kore-orch"),
    ("korenet-koreorchestrator", "korenet-koreorchestrator"),
    ("korenet-accounts-orchestrator", "korenet-accounts-orchestrator"),
    ("korenet-lick", None),
    ("korenet-sentinel", None),
    ("korenet-koresettlement", None),
    ("korenet-settlement-authority", None),
    ("korenet-ledger-core", None),
    ("korenet-ledgertruth", None),
]

for svc_name, pod_prefix in degraded:
    # Get endpoints
    ep = subprocess.run(
        ["kubectl", "get", "endpoints", svc_name, "-n", "default", "-o", "json"],
        capture_output=True, text=True
    )
    if ep.returncode != 0:
        print(f"{svc_name}: NO ENDPOINT RESOURCE")
        continue
    data = json.loads(ep.stdout)
    subsets = data.get("subsets", [])
    addresses = []
    for s in subsets:
        addresses.extend(s.get("addresses", []))
    print(f"{svc_name}: {len(addresses)} endpoint(s) {'✓' if addresses else '✗ EMPTY'}")
    for addr in addresses[:2]:
        print(f"  → {addr.get('ip')} ({addr.get('targetRef',{}).get('name','')})")

print()
print("=== Checking pod labels for kore-orch pods ===")
for pod_name in ["kore-orch-54cfc559c6-7ggbw", "korenet-koreorchestrator-54f8d668fc-pznn2", "korenet-accounts-orchestrator-5fcd66d4-p6bp9"]:
    r = subprocess.run(
        ["kubectl", "get", "pod", pod_name, "-n", "default", "-o", "jsonpath={.metadata.labels}"],
        capture_output=True, text=True
    )
    if r.returncode == 0:
        print(f"\n{pod_name}:")
        labels = json.loads(r.stdout)
        for k, v in labels.items():
            print(f"  {k}: {v}")
    else:
        print(f"{pod_name}: not found")
