import sys, json
sys.path.insert(0, r'c:\Code\KoreNet\KoreNet')

print("=== LAUNCHER 2: QuantumSovereignLauncher ===")
from korenet_infrastructure.sovereign.quantum_sovereign_launcher import QuantumSovereignLauncher, IS_REAL_IMPLEMENTATION as QSL_REAL
assert QSL_REAL, "IS_REAL_IMPLEMENTATION is False — FAIL-CLOSED"
qsl = QuantumSovereignLauncher()
result = qsl.launch()
print(json.dumps({
    "IS_REAL_IMPLEMENTATION": True,
    "status": result["status"],
    "node_count": result["node_count"],
    "region_count": result["region_count"],
    "system_count": result["system_count"],
    "lick_signature": result["lick_signature_hex"][:32] + "...",
    "evidence_path": result["evidence_path"]
}, indent=2))
