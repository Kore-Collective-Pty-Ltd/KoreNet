#!/usr/bin/env python3
"""
Targeted fix for the 5 contexts that failed in the main run:
1. GSSCDbContext        - uses gssc."__EFMigrationsHistory" schema
2. SAPaymentVisibility  - migrations in Data/Migrations/ (missed by main script)
3. MLGAnomalyHunt       - ServiceBus version bumped to 7.18.2
4. KoreNetLedgerDbContext - uses ledger."__EFMigrationsHistory" schema
5. SentinelDbContext (Escalation) - jsonb cast migration now uses raw SQL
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

# (context, rel_project_path, migrations_dir_override, history_schema, history_table)
CONTEXTS = [
    (
        "GSSCDbContext",
        "GSSC.Module/GSSC.Module.csproj",
        None,
        "gssc",
        "__EFMigrationsHistory",
    ),
    (
        "SAPaymentVisibilityDbContext",
        "KoreNet.SAPaymentVisibility.Module/KoreNet.SAPaymentVisibility.Module.csproj",
        "KoreNet.SAPaymentVisibility.Module/Data/Migrations",
        "public",
        "__EFMigrationsHistory",
    ),
    (
        "MLGAnomalyHuntDbContext",
        "MLG.AnomalyHunt.Module/MLG.AnomalyHunt.Module.csproj",
        None,
        "public",
        "__EFMigrationsHistory",
    ),
    (
        "KoreNetLedgerDbContext",
        "src/KoreNet.Data/KoreNet.Data.csproj",
        None,
        "ledger",
        "__EFMigrationsHistory",
    ),
    (
        "SentinelDbContext",
        "Sentinel.Escalation.Module/Sentinel.Escalation.Module.csproj",
        None,
        "public",
        "__EFMigrationsHistory",
    ),
]


def proj_dir(rel_path):
    return os.path.dirname(os.path.join(ROOT, rel_path.replace("/", os.sep)))


def migrations_dir(rel_path, override=None):
    if override:
        return os.path.join(ROOT, override.replace("/", os.sep))
    return os.path.join(proj_dir(rel_path), "Migrations")


def get_migration_ids(rel_path, override=None):
    mdir = migrations_dir(rel_path, override)
    if not os.path.exists(mdir):
        return []
    files = glob.glob(os.path.join(mdir, "*_*.cs"))
    files = [f for f in files if not f.endswith(".Designer.cs")]
    return sorted(os.path.basename(f).replace(".cs", "") for f in files)


def baseline_schema(migration_ids, schema, table, exclude_pattern=None):
    """Insert migration IDs into schema.table, creating schema+table if needed."""
    to_insert = [
        mid
        for mid in migration_ids
        if not exclude_pattern or not re.search(exclude_pattern, mid)
    ]
    with psycopg2.connect(**DB_KW) as conn:
        with conn.cursor() as cur:
            # Ensure the schema exists
            cur.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
            # Ensure the migrations history table exists in that schema
            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS "{schema}"."{table}" (
                    "MigrationId" character varying(150) NOT NULL,
                    "ProductVersion" character varying(32) NOT NULL,
                    CONSTRAINT "PK_{table}" PRIMARY KEY ("MigrationId")
                )
            """
            )
            inserted = 0
            for mid in to_insert:
                cur.execute(
                    f'INSERT INTO "{schema}"."{table}" ("MigrationId", "ProductVersion") '
                    f"VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (mid, "9.0.6"),
                )
                inserted += cur.rowcount
        conn.commit()
    return inserted


def build_proj(rel_path):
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


results = {"ok": [], "fail": []}

for context, rel_path, mig_ovr, hist_schema, hist_table in CONTEXTS:
    label = f"{context} ({os.path.basename(rel_path.rstrip('/'))[:-7]})"
    log.info("=== %s ===", label)

    full_proj = os.path.join(ROOT, rel_path.replace("/", os.sep))
    if not os.path.exists(full_proj):
        log.warning("  Project not found: %s — SKIP", full_proj)
        results["fail"].append((label, "project not found"))
        continue

    # Step 0: baseline migrations into the context-correct schema.table
    mids = get_migration_ids(rel_path, mig_ovr)
    if mids:
        n = baseline_schema(mids, hist_schema, hist_table)
        log.info(
            "  Baselined %d migration IDs into %s.%s (%d inserted)",
            len(mids),
            hist_schema,
            hist_table,
            n,
        )
    else:
        log.info("  No migrations found")

    # Step 1: Build
    bcode, bout = build_proj(rel_path)
    if bcode != 0:
        log.error("  Build FAILED:\n%s", bout[-600:])
        results["fail"].append((label, "build failed: " + bout[-300:]))
        continue
    log.info("  Build OK")

    # Step 2: database update
    code, out = run_ef(
        ["database", "update", "--context", context, "--connection", CONN], rel_path
    )

    if code == 0:
        log.info("  OK")
        results["ok"].append(label)
        continue

    if "PendingModelChangesWarning" in out:
        log.info("  PendingModelChanges — adding migration...")
        full_proj = os.path.join(ROOT, rel_path.replace("/", os.sep))
        pdir = os.path.dirname(full_proj)
        mig_name = f"PendingModelSync_{context}"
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

        mids_new = get_migration_ids(rel_path, mig_ovr)
        baseline_schema(
            mids_new, hist_schema, hist_table, exclude_pattern=re.escape(mig_name)
        )

        bcode2, bout2 = build_proj(rel_path)
        if bcode2 != 0:
            log.error("  Rebuild FAILED:\n%s", bout2[-400:])
            results["fail"].append((label, "rebuild after add failed"))
            continue

        code2, out2 = run_ef(
            ["database", "update", "--context", context, "--connection", CONN], rel_path
        )
        if code2 == 0:
            log.info("  OK after adding migration")
            results["ok"].append(label)
        else:
            log.error("  FAIL after add:\n%s", out2[-600:])
            results["fail"].append((label, out2[-300:]))

    else:
        log.error("  FAIL:\n%s", out[-500:])
        results["fail"].append((label, out[-300:]))


print("\n" + "=" * 60)
print(f"OK  ({len(results['ok'])}): {', '.join(results['ok'])}")
print(f"\nFAIL ({len(results['fail'])}):")
for label, msg in results["fail"]:
    print(f"  {label}: {msg[:200]}")
