import sys, json
sys.path.insert(0, r'c:\Code\KoreNet\KoreNet')

print("=== LAUNCHER 3: SovereignQuantumGlobalSystemLauncher ===")
from korenet_infrastructure.sovereign.sovereign_quantum_global_system_launcher import SovereignQuantumGlobalSystemLauncher, IS_REAL_IMPLEMENTATION as SQGL_REAL
assert SQGL_REAL, "IS_REAL_IMPLEMENTATION is False — FAIL-CLOSED"
launcher = SovereignQuantumGlobalSystemLauncher()
result = launcher.launch()
cert = result["certificate"]
print(json.dumps({
    "IS_REAL_IMPLEMENTATION": True,
    "status": result["status"],
    "certificate_id": cert["certificate_id"],
    "quantum_nodes": cert["quantum_node_count"],
    "regions": cert["region_count"],
    "korenation_systems": cert["korenation_system_count"],
    "products": cert["product_count"],
    "global_systems": cert["global_system_count"],
    "lick_signature": result["lick_signature_hex"][:32] + "...",
    "evidence_path": result["evidence_path"]
}, indent=2))
