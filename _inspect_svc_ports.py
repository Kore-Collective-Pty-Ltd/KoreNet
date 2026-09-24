import subprocess, json

svcs = [
    "korenet-kore-orch",
    "korenet-koreorchestrator",
    "korenet-lick",
    "korenet-sentinel",
    "korenet-ledger-core",
    "korenet-ledgertruth",
    "korenet-koresettlement",
    "korenet-settlement-authority",
    "korenet-settlement-clearing",
    "korenet-kore-reconcile",
    "korenet-koreguard",
    "korenet-korevault-ledger",
    "korenet-korerouter",
    "korenet-accounts-orchestrator",
    "korenet-korecardorchestrator",
    "korenet-quest",
    "korenet-korechain-orchestration",
]

for svc in svcs:
    result = subprocess.run(
        ["kubectl", "get", "svc", svc, "-n", "default", "-o", "json"],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"NOT FOUND: {svc}")
        continue
    data = json.loads(result.stdout)
    name = data["metadata"]["name"]
    selector = data["spec"].get("selector", {})
    ports = data["spec"]["ports"]
    print(f"\n=== {name} ===")
    print(f"  selector: {selector}")
    for p in ports:
        print(f"  port {p['port']} -> targetPort {p.get('targetPort','?')} ({p['protocol']})")
