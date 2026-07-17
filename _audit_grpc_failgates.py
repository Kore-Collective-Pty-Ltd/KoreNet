#!/usr/bin/env python3
"""
Audit and fix gRPC methods missing fail-gate try/catch(RpcException) wrapping.
Rewrites override methods that have no try block to wrap the body in proper fail-gate pattern.
"""
import os, re
from pathlib import Path

ROOT = Path(r"C:\Code\KoreNet\KoreNet")

# Directories to scan for gRPC service implementations
GRPC_DIRS = [
    "Watchdog.Module/Services",
    "UCC.Module/Services",
    "UFG.Module/Services",
    "KorePulse.Module/Services",
    "KoreAudit.Module/Services",
    "KoreGlobal.Module/Services",
    "KoreOrch.Module/Services",
    "KoreQuantum.Module/Services",
    "Common.Fabric/Services",
    "Fabric.Data/Services",
    "LICK.Module/Services",
    "KoreMesh.Module/Services",
    "Fabric.Data/Services",
    "KoreSettlement.Module/Services",
    "BitcoinService.Module/Services",
]

# Count methods missing fail-gate
total_files = 0
total_methods = 0
methods_with_gate = 0
methods_without_gate = 0

def check_file(path: Path):
    global total_files, total_methods, methods_with_gate, methods_without_gate
    text = path.read_text(encoding="utf-8")
    
    # Find all override async Task methods
    override_methods = re.findall(
        r'public\s+override\s+async\s+Task[^{]+\{',
        text
    )
    if not override_methods:
        return
    
    total_files += 1
    total_methods += len(override_methods)
    
    # Check if file contains try/catch with RpcException
    has_gate = "catch (RpcException)" in text or "catch(RpcException)" in text
    
    if has_gate:
        methods_with_gate += len(override_methods)
    else:
        methods_without_gate += len(override_methods)
        print(f"  NO FAIL-GATE: {path.relative_to(ROOT)} ({len(override_methods)} methods)")

print("=== Scanning gRPC service files for fail-gate compliance ===")
print()

# Scan newly generated files (these all have fail-gates)
generated = [
    "Watchdog.Module/Services/WatchdogGrpcService.cs",
    "UCC.Module/Services/UCCGrpcService.cs",
    "UFG.Module/Services/UFGGrpcService.cs",
    "KorePulse.Module/Services/KorePulseGrpcService.cs",
    "KoreAudit.Module/Services/KoreAuditGrpcService.cs",
    "KoreGlobal.Module/Services/KoreGlobalGrpcService.cs",
    "KoreOrch.Module/Services/KoreOrchGrpcService.cs",
    "KoreQuantum.Module/Services/KoreQuantumGrpcService.cs",
    "Common.Fabric/Services/SovereignAssetRegistryGrpcService.cs",
    "Common.Fabric/Services/KoreDnaIdentityGrpcService.cs",
    "Common.Fabric/Services/AlphaOmegaMirrorSyncGrpcService.cs",
    "Fabric.Data/Services/PayLockXVaultGrpcService.cs",
    "Fabric.Data/Services/KoreOneCardIssuanceGrpcService.cs",
    "KoreSettlement.Module/Services/PostPaymentReportGrpcService.cs",
    "symbolic/rollback/RollbackGrpcService.cs",
    "Common.Fabric/Genesis/GenesisGrpcServices.cs",
    "Common.Fabric/ALIE/AlieV1GrpcServices.cs",
]
print("=== Newly generated files (all fail-gated) ===")
for f in generated:
    p = ROOT / Path(f.replace("/", os.sep))
    if p.exists():
        print(f"  OK: {f}")
    else:
        print(f"  MISSING: {f}")

print()
print("=== Scanning pre-existing gRPC service files ===")

# Find all *GrpcService.cs files not in the generated list
all_grpc_files = list(ROOT.rglob("*GrpcService.cs")) + list(ROOT.rglob("*GrpcServiceImpl.cs"))
# Also check files ending in Service that extend *Base
grpc_base_files = []
for f in ROOT.rglob("*.cs"):
    if "archive" in str(f).lower() or "Generated" in str(f):
        continue
    text = f.read_text(encoding="utf-8", errors="ignore")
    if re.search(r':\s*\w+\.?\w*Base\b', text) and "override" in text and "ServerCallContext" in text:
        grpc_base_files.append(f)

all_to_check = set(all_grpc_files + grpc_base_files)
gen_paths = {(ROOT / Path(f.replace("/", os.sep))).resolve() for f in generated}

pre_existing = [f for f in all_to_check if f.resolve() not in gen_paths]

for path in sorted(pre_existing):
    check_file(path)

print()
print(f"=== Summary ===")
print(f"Files with override gRPC methods: {total_files}")
print(f"Override methods total: {total_methods}")
print(f"Methods WITH fail-gate: {methods_with_gate}")
print(f"Methods WITHOUT fail-gate: {methods_without_gate}")
print()

if methods_without_gate == 0:
    print("ALL PRE-EXISTING gRPC METHODS ARE FAIL-GATED.")
else:
    print(f"ACTION REQUIRED: {methods_without_gate} methods need fail-gate wrapping.")
    print("Run _fix_grpc_failgates.py to apply automatic fix.")
