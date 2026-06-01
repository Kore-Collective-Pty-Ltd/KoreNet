import sys, json, os
sys.path.insert(0, r'c:\Code\KoreNet\KoreNet')

print("=== LAUNCHER 1: ProductionActivationLauncher ===")
from korenet_infrastructure.sovereign.production_activation_launcher import ProductionActivationLauncher, IS_REAL_IMPLEMENTATION as PAL_REAL
assert PAL_REAL, "IS_REAL_IMPLEMENTATION is False — FAIL-CLOSED"
pal = ProductionActivationLauncher()
cert = pal.activate_all()
print(json.dumps({
    "IS_REAL_IMPLEMENTATION": True,
    "certificate_id": cert.certificate_id,
    "products_activated": len(cert.products),
    "lick_signature": cert.lick_signature_hex[:32] + "...",
    "evidence_path": cert.evidence_path
}, indent=2))
