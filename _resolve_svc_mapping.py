"""
Find non-prefixed canonical services for degraded entries and check their endpoints.
Outputs the correct svc/port mapping for each degraded service in the registry.
"""
import subprocess, json

DEGRADED_NAMES = [
    # (registry_name, current_svc, current_port)
    ("kore-orch",                   "korenet-kore-orch",               80),
    ("koreorchestrator",            "korenet-koreorchestrator",        80),
    ("accounts-orchestrator",       "korenet-accounts-orchestrator",   80),
    ("central-orchestration-legacy","korenet-central-orchestration",   80),
    ("korecard-orchestrator",       "korenet-korecardorchestrator",    80),
    ("koresettlement",              "korenet-koresettlement",          80),
    ("settlement-authority",        "korenet-settlement-authority",    80),
    ("settlement-clearing",         "korenet-settlement-clearing",     80),
    ("kore-reconcile",              "korenet-kore-reconcile",          8080),
    ("korerouter",                  "korenet-korerouter",              80),
    ("lick",                        "korenet-lick",                    80),
    ("sentinel",                    "korenet-sentinel",                80),
    ("koreguard",                   "korenet-koreguard",               80),
    ("ledger-core",                 "korenet-ledger-core",             80),
    ("ledgertruth",                 "korenet-ledgertruth",             8080),
    ("korevault-ledger",            "korenet-korevault-ledger",        80),
    ("quest",                       "korenet-quest",                   80),
]

def get_svc_info(svc_name):
    r = subprocess.run(
        ["kubectl", "get", "svc", svc_name, "-n", "default", "-o", "json"],
        capture_output=True, text=True
    )
    if r.returncode != 0:
        return None
    return json.loads(r.stdout)

def get_endpoints(svc_name):
    r = subprocess.run(
        ["kubectl", "get", "endpoints", svc_name, "-n", "default", "-o", "json"],
        capture_output=True, text=True
    )
    if r.returncode != 0:
        return 0
    data = json.loads(r.stdout)
    count = sum(len(s.get("addresses", [])) for s in data.get("subsets", []))
    return count

def get_svc_ports(svc_name):
    """Returns list of (port, targetPort) tuples"""
    data = get_svc_info(svc_name)
    if not data:
        return None
    ports = []
    for p in data["spec"]["ports"]:
        ports.append((p["port"], p.get("targetPort", "?")))
    return ports

print("=" * 70)
print("DEGRADED SERVICE RESOLUTION")
print("=" * 70)

for reg_name, current_svc, current_port in DEGRADED_NAMES:
    # Try candidates: strip korenet- prefix, exact name, various alternatives
    base = current_svc.replace("korenet-", "")
    candidates = [base, current_svc]
    # Special cases
    if reg_name == "korecard-orchestrator":
        candidates = ["korecardorchestrator", "cardorchestrator", "card-orchestrator", current_svc]
    elif reg_name == "central-orchestration-legacy":
        candidates = ["central-orchestration", "korenet-central-orchestration"]
    elif reg_name == "kore-reconcile":
        candidates = ["kore-reconcile", "korenet-kore-reconcile", "reconciliation"]

    print(f"\n[{reg_name}] (current: {current_svc}:{current_port})")
    
    for cand in candidates:
        ports = get_svc_ports(cand)
        if ports is None:
            print(f"  {cand}: NOT FOUND")
            continue
        ep_count = get_endpoints(cand)
        ep_mark = "✓" if ep_count > 0 else "✗ EMPTY"
        port_str = ", ".join(f"port {p}→tp{t}" for p, t in ports)
        print(f"  {cand}: {ep_count} endpoints {ep_mark} | {port_str}")
        
        if ep_count > 0:
            # Determine best probe port (prefer 8080 if available, else first)
            http_port = None
            for p, t in ports:
                if t in (8080, "8080") or p in (8080, 8081):
                    http_port = p
                    break
            if http_port is None:
                http_port = ports[0][0]
            print(f"  → RECOMMENDED: svc={cand}, port={http_port}")

print("\n" + "=" * 70)
