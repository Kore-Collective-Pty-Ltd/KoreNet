#!/usr/bin/env python3
"""
Bulk EF migration fixer.
For each failing context:
  1. Try database update --configuration Release
  2. If PendingModelChangesWarning, add a migration then retry
  3. If 42P07, generate idempotent SQL and apply it
"""
import subprocess
import os
import sys
import logging

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')
log = logging.getLogger()

ROOT = r"c:\Code\KoreNetFinal\KoreNet"
CONN = os.environ.get("POSTGRES_CONNECTION_STRING") or os.environ.get("DATABASE_CONNECTION_STRING")
if not CONN:
    raise RuntimeError("Set POSTGRES_CONNECTION_STRING before running this script.")

# Set env for design-time factories
env = os.environ.copy()
env["POSTGRES_CONNECTION_STRING"] = CONN
env["DATABASE_CONNECTION_STRING"] = CONN

# All contexts still needing fixing: (context_name, rel_project_path)
CONTEXTS = [
    # Confirmed PendingModelChanges
    ("ReconcileDbContext",          "KoreReconcile.Data/KoreReconcile.Data.csproj"),
    ("CasesDbContext",              "src/modules/KoreNet.Cases/KoreNet.Cases.Infrastructure/KoreNet.Cases.Infrastructure.csproj"),
    ("ComplianceDbContext",         "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Infrastructure/KoreNet.Compliance.SA.Infrastructure.csproj"),
    ("GLControlDbContext",          "src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Infrastructure/KoreNet.GLControl.SA.Infrastructure.csproj"),
    ("VerificationDbContext",       "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Infrastructure/KoreNet.PostGenesisVerification.Infrastructure.csproj"),
    ("ReadinessDbContext",          "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/KoreNet.PreGenesisReadiness.Infrastructure.csproj"),
    ("TreasuryDbContext",           "src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Infrastructure/KoreNet.Treasury.SA.Infrastructure.csproj"),
    # Build-failed (many may also have PendingModelChanges)
    ("GSSCDbContext",               "GSSC.Module/GSSC.Module.csproj"),
    ("CardOrchestratorDbContext",   "KoreCardOrchestrator.Module/KoreCardOrchestrator.Module.csproj"),
    ("AccountsOrchestratorDbContext","KoreNet.AccountsOrchestrator.Module/KoreNet.AccountsOrchestrator.Module.csproj"),
    ("SAPaymentVisibilityDbContext","KoreNet.SAPaymentVisibility.Module/KoreNet.SAPaymentVisibility.Module.csproj"),
    ("MLGAnomalyHuntDbContext",     "MLG.AnomalyHunt.Module/MLG.AnomalyHunt.Module.csproj"),
    ("SentinelInboundDbContext",    "Sentinel.Inbound.Module/Sentinel.Inbound.Module.csproj"),
    ("KoreNetLedgerDbContext",      "src/KoreNet.Data/KoreNet.Data.csproj"),
    # Sentinel worker context (different from Sentinel.Core duplicate)
    ("SentinelDbContext",           "Sentinel/KoreNet.Sentinel.Worker/KoreNet.Sentinel.Worker.csproj"),
]

def run_ef(args, proj_path):
    full_proj = os.path.join(ROOT, proj_path.replace("/", os.sep))
    proj_dir = os.path.dirname(full_proj)
    cmd = ["dotnet", "ef"] + args + [
        "--project", full_proj,
        "--startup-project", full_proj,
        "--configuration", "Release",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300, env=env, cwd=proj_dir)
    return result.returncode, result.stdout + result.stderr

results = {"ok": [], "fail_42p07": [], "fail_other": []}

for context, rel_path in CONTEXTS:
    log.info("=== Processing %s ===", context)
    proj = os.path.join(ROOT, rel_path.replace("/", os.sep))

    if not os.path.exists(proj):
        log.warning("  Project not found: %s", proj)
        results["fail_other"].append((context, "project not found"))
        continue

    # Step 1: Try database update
    code, out = run_ef(["database", "update", "--context", context, "--connection", CONN], rel_path)

    if code == 0:
        log.info("  OK (no migration needed)")
        results["ok"].append(context)
        continue

    if "PendingModelChangesWarning" in out:
        log.info("  PendingModelChanges -> adding migration PendingModelSync_%s", context)
        add_code, add_out = run_ef(["migrations", "add", f"PendingModelSync_{context}", "--context", context], rel_path)
        if add_code != 0:
            log.error("  migrations add FAILED: %s", add_out[-500:])
            results["fail_other"].append((context, "migrations add failed: " + add_out[-200:]))
            continue
        # Retry database update
        code2, out2 = run_ef(["database", "update", "--context", context, "--connection", CONN], rel_path)
        if code2 == 0:
            log.info("  OK after migrations add")
            results["ok"].append(context)
        else:
            log.error("  FAIL after migrations add: %s", out2[-300:])
            results["fail_other"].append((context, out2[-200:]))
    elif "42P07" in out:
        log.warning("  42P07 table already exists (needs manual __EFMigrationsHistory fix)")
        results["fail_42p07"].append((context, rel_path))
    elif "Build failed" in out:
        log.error("  Build FAILED: %s", out[-300:])
        results["fail_other"].append((context, "build failed: " + out[-200:]))
    else:
        log.error("  FAIL (unknown): %s", out[-300:])
        results["fail_other"].append((context, out[-200:]))

print("\n" + "="*60)
print(f"OK ({len(results['ok'])}): {', '.join(results['ok'])}")
print(f"\nFAIL 42P07 ({len(results['fail_42p07'])}): {', '.join(c for c,_ in results['fail_42p07'])}")
print(f"\nFAIL other ({len(results['fail_other'])}): {', '.join(c for c,_ in results['fail_other'])}")
for c, msg in results["fail_other"]:
    print(f"  {c}: {msg[:120]}")
