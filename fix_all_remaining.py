#!/usr/bin/env python3
"""
Comprehensive migration fixer for all remaining failing contexts.

Strategy for each context:
1. Baseline all existing migrations into __EFMigrationsHistory (ON CONFLICT DO NOTHING)
2. Run 'dotnet ef database update' with SourceLink disabled
3. If PendingModelChangesWarning: add migration, re-baseline (excl. new one), re-update
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run."
)


import glob
import logging
import os
import re
import subprocess

import psycopg2

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
log = logging.getLogger()

ROOT = r"c:\Code\KoreNetFinal\KoreNet"
CONN = os.environ.get("POSTGRES_CONNECTION_STRING") or os.environ.get(
    "DATABASE_CONNECTION_STRING"
)
if not CONN:
    raise RuntimeError("Set POSTGRES_CONNECTION_STRING before running this script.")
import urllib.parse as _up

_p = {k: v for part in CONN.split(";") if "=" in part for k, v in [part.split("=", 1)]}
DB_KW = {
    "host": _p.get("Host", _p.get("host", "")),
    "user": _p.get("Username", _p.get("username", "")),
    "password": _p.get("Password", _p.get("password", "")),
    "dbname": _p.get("Database", _p.get("database", "")),
    "port": int(_p.get("Port", _p.get("port", 5432))),
    "sslmode": "require",
}

env = os.environ.copy()
env["POSTGRES_CONNECTION_STRING"] = CONN
env["DATABASE_CONNECTION_STRING"] = CONN

# All remaining contexts to fix
# (context_name, rel_project_path, migrations_subdir_override_or_None)
CONTEXTS = [
    # --- Group 1: Previously build-failed (SourceLink lock) ---
    ("GSSCDbContext", "GSSC.Module/GSSC.Module.csproj", None),
    (
        "CardOrchestratorDbContext",
        "KoreCardOrchestrator.Module/KoreCardOrchestrator.Module.csproj",
        None,
    ),
    (
        "AccountsOrchestratorDbContext",
        "KoreNet.AccountsOrchestrator.Module/KoreNet.AccountsOrchestrator.Module.csproj",
        None,
    ),
    (
        "SAPaymentVisibilityDbContext",
        "KoreNet.SAPaymentVisibility.Module/KoreNet.SAPaymentVisibility.Module.csproj",
        None,
    ),
    (
        "MLGAnomalyHuntDbContext",
        "MLG.AnomalyHunt.Module/MLG.AnomalyHunt.Module.csproj",
        None,
    ),
    (
        "SentinelInboundDbContext",
        "Sentinel.Inbound.Module/Sentinel.Inbound.Module.csproj",
        None,
    ),
    ("KoreNetLedgerDbContext", "src/KoreNet.Data/KoreNet.Data.csproj", None),
    (
        "SentinelDbContext",
        "Sentinel/KoreNet.Sentinel.Worker/KoreNet.Sentinel.Worker.csproj",
        None,
    ),
    # --- Group 2: 42P07 after PendingModelSync was added ---
    (
        "CasesDbContext",
        "src/modules/KoreNet.Cases/KoreNet.Cases.Infrastructure/KoreNet.Cases.Infrastructure.csproj",
        None,
    ),
    (
        "ComplianceDbContext",
        "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Infrastructure/KoreNet.Compliance.SA.Infrastructure.csproj",
        None,
    ),
    (
        "GLControlDbContext",
        "src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Infrastructure/KoreNet.GLControl.SA.Infrastructure.csproj",
        None,
    ),
    (
        "TreasuryDbContext",
        "src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Infrastructure/KoreNet.Treasury.SA.Infrastructure.csproj",
        None,
    ),
    # --- Group 3: Original 42P07 from first migration_runner run ---
    ("WatchdogDbContext", "Watchdog.Module/Watchdog.Module.csproj", None),
    (
        "ApprovalsDbContext",
        "src/modules/KoreNet.Approvals/KoreNet.Approvals.Infrastructure/KoreNet.Approvals.Infrastructure.csproj",
        None,
    ),
    (
        "BankservDbContext",
        "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Infrastructure/KoreNet.Bankserv.SA.Infrastructure.csproj",
        None,
    ),
    (
        "ChannelDbContext",
        "src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Infrastructure/KoreNet.Channel.SA.Infrastructure.csproj",
        None,
    ),
    (
        "ClearingDbContext",
        "src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Infrastructure/KoreNet.Clearing.SA.Infrastructure.csproj",
        None,
    ),
    (
        "PaymentsSADbContext",
        "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Infrastructure/KoreNet.Payments.SA.Infrastructure.csproj",
        None,
    ),
    (
        "VisibilityEngineDbContext",
        "src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Infrastructure/KoreNet.VisibilityEngine.SA.Infrastructure.csproj",
        None,
    ),
    (
        "CreditReconciliationDbContext",
        "KoreVault.CreditReconciliation/KoreVault.CreditReconciliation.csproj",
        None,
    ),
    (
        "SentinelDbContext",
        "Sentinel.Escalation.Module/Sentinel.Escalation.Module.csproj",
        None,
    ),
    ("SentinelDbContext", "Sentinel.Module/Sentinel.Module.csproj", None),
]


# ─── Helpers ────────────────────────────────────────────────────────────────


def proj_dir(rel_path):
    return os.path.dirname(os.path.join(ROOT, rel_path.replace("/", os.sep)))


def migrations_dir(rel_path, override=None):
    if override:
        return os.path.join(ROOT, override.replace("/", os.sep))
    return os.path.join(proj_dir(rel_path), "Migrations")


def get_migration_ids(rel_path, override=None):
    """Return sorted list of migration IDs from *.cs files (excl. Designer.cs)."""
    mdir = migrations_dir(rel_path, override)
    if not os.path.exists(mdir):
        return []
    files = glob.glob(os.path.join(mdir, "*_*.cs"))
    files = [f for f in files if not f.endswith(".Designer.cs")]
    return sorted(os.path.basename(f).replace(".cs", "") for f in files)


def baseline(migration_ids, exclude_pattern=None):
    """Insert migration IDs into __EFMigrationsHistory. Returns inserted count."""
    to_insert = [
        mid
        for mid in migration_ids
        if not exclude_pattern or not re.search(exclude_pattern, mid)
    ]
    if not to_insert:
        return 0
    with psycopg2.connect(**DB_KW) as conn:
        with conn.cursor() as cur:
            for mid in to_insert:
                cur.execute(
                    'INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion") '
                    "VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (mid, "9.0.6"),
                )
        conn.commit()
    return len(to_insert)


def build_proj(rel_path):
    """Build the project with SourceLink disabled. Returns (code, output)."""
    full_proj = os.path.join(ROOT, rel_path.replace("/", os.sep))
    pdir = os.path.dirname(full_proj)
    cmd = [
        "dotnet",
        "build",
        full_proj,
        "--configuration",
        "Release",
        "/p:EnableSourceLink=false",
        "/p:PublishRepositoryUrl=false",
        "--nologo",
        "-v",
        "q",
    ]
    result = subprocess.run(
        cmd, capture_output=True, text=True, timeout=300, env=env, cwd=pdir
    )
    return result.returncode, result.stdout + result.stderr


def run_ef(args, rel_path):
    full_proj = os.path.join(ROOT, rel_path.replace("/", os.sep))
    pdir = os.path.dirname(full_proj)
    cmd = (
        ["dotnet", "ef"]
        + args
        + [
            "--project",
            full_proj,
            "--startup-project",
            full_proj,
            "--configuration",
            "Release",
            "--no-build",
        ]
    )
    result = subprocess.run(
        cmd, capture_output=True, text=True, timeout=300, env=env, cwd=pdir
    )
    return result.returncode, result.stdout + result.stderr


# ─── Main loop ──────────────────────────────────────────────────────────────

results = {"ok": [], "fail": []}

for context, rel_path, mig_ovr in CONTEXTS:
    label = f"{context} ({os.path.basename(rel_path.rstrip('/'))[:-7]})"
    log.info("=== %s ===", label)

    full_proj = os.path.join(ROOT, rel_path.replace("/", os.sep))
    if not os.path.exists(full_proj):
        log.warning("  Project not found: %s — SKIP", full_proj)
        results["fail"].append((label, "project not found"))
        continue

    # Step 0: baseline all existing migrations into history
    mids = get_migration_ids(rel_path, mig_ovr)
    if mids:
        n = baseline(mids)
        log.info("  Baselined %d migration IDs (%d inserted)", len(mids), n)
    else:
        log.info("  No migrations dir / no migrations found")

    # Step 0b: Build with SourceLink disabled
    bcode, bout = build_proj(rel_path)
    if bcode != 0:
        log.error("  Build FAILED:\n%s", bout[-600:])
        results["fail"].append((label, "build failed: " + bout[-300:]))
        continue
    log.info("  Build OK")

    # Step 1: try database update
    code, out = run_ef(
        ["database", "update", "--context", context, "--connection", CONN], rel_path
    )

    if code == 0:
        log.info("  OK")
        results["ok"].append(label)
        continue

    if "PendingModelChangesWarning" in out:
        log.info("  PendingModelChanges — adding migration...")
        mig_name = f"PendingModelSync_{context}"
        # Need --no-build because we already built with SourceLink disabled
        full_proj = os.path.join(ROOT, rel_path.replace("/", os.sep))
        pdir = os.path.dirname(full_proj)
        add_cmd = [
            "dotnet",
            "ef",
            "migrations",
            "add",
            mig_name,
            "--context",
            context,
            "--project",
            full_proj,
            "--startup-project",
            full_proj,
            "--configuration",
            "Release",
            "--no-build",
        ]
        add_res = subprocess.run(
            add_cmd, capture_output=True, text=True, timeout=300, env=env, cwd=pdir
        )
        if add_res.returncode != 0:
            log.error(
                "  migrations add FAILED:\n%s", (add_res.stdout + add_res.stderr)[-600:]
            )
            results["fail"].append((label, "migrations add failed"))
            continue

        # Re-baseline all OLD migrations (exclude the just-added one)
        mids_new = get_migration_ids(rel_path, mig_ovr)
        baseline(mids_new, exclude_pattern=re.escape(mig_name))

        # Rebuild to pick up new migration file
        bcode2, bout2 = build_proj(rel_path)
        if bcode2 != 0:
            log.error("  Rebuild after add FAILED:\n%s", bout2[-400:])
            results["fail"].append((label, "rebuild after add failed"))
            continue

        code2, out2 = run_ef(
            ["database", "update", "--context", context, "--connection", CONN], rel_path
        )
        if code2 == 0:
            log.info("  OK after adding migration")
            results["ok"].append(label)
        else:
            log.error("  FAIL after migration add:\n%s", out2[-600:])
            results["fail"].append((label, out2[-300:]))

    elif "42P07" in out:
        # Still 42P07 even after baselining — maybe a PendingModelSync migration wasn't baselined
        # Try inserting ANY migration IDs that might appear in the error context
        log.warning("  Still 42P07 after baseline — output:\n%s", out[-500:])
        results["fail"].append((label, "42P07 after baseline: " + out[-200:]))

    elif "Build failed" in out:
        log.error("  Build FAILED:\n%s", out[-600:])
        results["fail"].append((label, "build failed: " + out[-300:]))

    else:
        log.error("  FAIL (unknown):\n%s", out[-500:])
        results["fail"].append((label, out[-300:]))


# ─── Summary ────────────────────────────────────────────────────────────────

print("\n" + "=" * 60)
print(f"OK  ({len(results['ok'])}): {', '.join(results['ok'])}")
print(f"\nFAIL ({len(results['fail'])}):")
for label, msg in results["fail"]:
    print(f"  {label}: {msg[:150]}")
