#!/usr/bin/env python3
"""
KoreNet FabricDb migration orchestration - ordered apply + verification.

Phases:
  1. preflight   - FABRIC_DB_CONN present, DB reachable
  2. apply       - _apply_pending_migrations.py (SQL + __EFMigrationsHistory sync)
  3. verify      - per-migration history + schema spot-checks
  4. probe       - optional POST /api/v1/sovereign/stack/orchestrate-all

Usage:
  export FABRIC_DB_CONN='Host=...;Port=5432;Database=korenet_fabric;Username=...;Password=...'
  python Scripts/run_migration_orchestration.py
  python Scripts/run_migration_orchestration.py --verify-only
  python Scripts/run_migration_orchestration.py --probe-orchestrate --swift SBZAZAJJ
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))


def _load_apply_module():
    """Load _apply_pending_migrations so apply and verify share one migration list."""
    spec = importlib.util.spec_from_file_location(
        "korenet_apply_pending_migrations", REPO_ROOT / "_apply_pending_migrations.py"
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load _apply_pending_migrations.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


# Verify exactly what apply applies. This used to be a hand-maintained copy that had
# drifted to 18 of the 33 applied migrations, so verification passed while silently
# checking half the set.
_APPLY = _load_apply_module()
MIGRATION_IDS: List[str] = list(dict.fromkeys(_APPLY.MIGRATION_IDS))
DEFERRED_MIGRATIONS: Dict[str, str] = dict(_APPLY.DEFERRED_MIGRATIONS)

VERIFY_CHECKS: List[Dict[str, str]] = [
    {
        "migration": "20260128022000_AddRailSyncSchema",
        "sql": "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'railsync' AND table_name = 'canonical_payment')",
    },
    {
        "migration": "20260507000001_VaultReservationV2",
        "sql": "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'VaultBalances')",
    },
    {
        "migration": "20260507000002_AddBlackscreenAttestations",
        "sql": "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'BlackscreenAttestations')",
    },
    {
        "migration": "20260508000001_AddAllInMemoryToEFPersistence",
        "sql": "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'SatoshiSettlementTransactions')",
    },
    {
        "migration": "20260508000002_SeedVzUsdVault",
        "sql": "SELECT EXISTS (SELECT 1 FROM \"Vaults\" WHERE \"Id\" = 'VZ-USD-VAULT')",
    },
    {
        "migration": "20260521000001_AddGenesisAnchors",
        "sql": "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'genesis_anchors')",
    },
    {
        "migration": "20260521000001_AddGenesisAnchors",
        "sql": "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'genesis_audit_logs')",
    },
    {
        "migration": "20260521000001_SeedKrakenVaultDataPlane",
        "sql": "SELECT EXISTS (SELECT 1 FROM \"Vaults\" WHERE \"Id\" = 'KRAKEN-TREASURY-VAULT-20B')",
    },
    {
        "migration": "20260521000002_SeedDeutscheVaultDataPlane",
        "sql": "SELECT EXISTS (SELECT 1 FROM \"Vaults\" WHERE \"Id\" = 'DEUTSCHE-TREASURY-VAULT-40B')",
    },
    {
        "migration": "20260524000001_SeedBankingPortalLinkedAccounts",
        "sql": "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'fx_rates')",
    },
    {
        "migration": "20260524000001_SeedBankingPortalLinkedAccounts",
        "sql": "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'canonical_payment_rail_sync_state')",
    },
    {
        "migration": "20260524000001_SeedBankingPortalLinkedAccounts",
        "sql": "SELECT COUNT(*) >= 4 FROM linked_bank_accounts WHERE linked_by = 'bryan@korenet.cloud'",
    },
]


def _load_dotenv() -> None:
    try:
        from korenet_lick_client import load_dotenv

        load_dotenv(REPO_ROOT)
    except Exception:
        env_file = REPO_ROOT / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"'))


def _parse_conn(raw: str) -> dict:
    d: dict = {}
    for part in raw.split(";"):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            d[k.strip().lower()] = v.strip()
    return d


def _connect():
    import psycopg2

    raw = os.environ.get("FABRIC_DB_CONN", "")
    if not raw:
        raise RuntimeError("FABRIC_DB_CONN not set")
    p = _parse_conn(raw)
    return psycopg2.connect(
        host=p["host"],
        port=int(p.get("port", "5432")),
        dbname=p["database"],
        user=p["username"],
        password=p["password"],
        sslmode="require",
    )


def phase_preflight() -> Dict[str, Any]:
    raw = os.environ.get("FABRIC_DB_CONN", "")
    if not raw:
        return {"ok": False, "error": "FABRIC_DB_CONN not set"}
    conn = _connect()
    cur = conn.cursor()
    cur.execute("SELECT current_database(), current_user")
    db, user = cur.fetchone()
    cur.close()
    conn.close()
    return {"ok": True, "database": db, "user": user}


def phase_apply() -> Dict[str, Any]:
    script = REPO_ROOT / "_apply_pending_migrations.py"
    proc = subprocess.run(
        [sys.executable, str(script)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    return {
        "ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "stdout": proc.stdout[-4000:],
        "stderr": proc.stderr[-2000:],
    }


def phase_verify() -> Dict[str, Any]:
    conn = _connect()
    cur = conn.cursor()
    results: Dict[str, Any] = {
        "ok": True,
        "migrations": {},
        "checks": [],
        "deferred": DEFERRED_MIGRATIONS,
        "counts": {
            "expected": len(MIGRATION_IDS),
            "deferred": len(DEFERRED_MIGRATIONS),
        },
    }

    cur.execute(
        'SELECT "MigrationId" FROM "__EFMigrationsHistory" WHERE "MigrationId" = ANY(%s)',
        (MIGRATION_IDS,),
    )
    applied = {r[0] for r in cur.fetchall()}
    for mid in MIGRATION_IDS:
        ok = mid in applied
        results["migrations"][mid] = ok
        if not ok:
            results["ok"] = False

    for check in VERIFY_CHECKS:
        cur.execute(check["sql"])
        exists = bool(cur.fetchone()[0])
        entry = {"migration": check["migration"], "ok": exists, "sql": check["sql"]}
        results["checks"].append(entry)
        if not exists:
            results["ok"] = False

    cur.close()
    conn.close()
    return results


def phase_probe_orchestrate(swift: str, correlation_id: str | None) -> Dict[str, Any]:
    probe = REPO_ROOT / "Scripts" / "probe_sovereign_orchestrate_all.py"
    cmd = [sys.executable, str(probe), "--swift", swift]
    if correlation_id:
        cmd.extend(["--correlation-id", correlation_id])
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
    body: Any = {}
    try:
        body = json.loads(proc.stdout)
    except Exception:
        body = {"raw": proc.stdout[-2000:]}
    return {"ok": proc.returncode == 0, "returncode": proc.returncode, "result": body, "stderr": proc.stderr[-1000:]}


def main() -> int:
    parser = argparse.ArgumentParser(description="KoreNet FabricDb migration orchestration")
    parser.add_argument("--verify-only", action="store_true", help="Skip apply; verify history + schema only")
    parser.add_argument("--skip-verify", action="store_true", help="Apply only; skip post-verify")
    parser.add_argument("--probe-orchestrate", action="store_true", help="Probe sovereign stack orchestrate-all after migrations")
    parser.add_argument("--swift", default="SBZAZAJJ", help="SWIFT for orchestrate-all probe")
    parser.add_argument("--correlation-id", default=None)
    args = parser.parse_args()

    _load_dotenv()
    report: Dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "phases": {},
    }

    print("=== Phase: preflight ===")
    preflight = phase_preflight()
    report["phases"]["preflight"] = preflight
    if not preflight.get("ok"):
        print(json.dumps(report, indent=2))
        return 1
    print(f"  OK - db={preflight['database']} user={preflight['user']}")

    if not args.verify_only:
        print("=== Phase: apply ===")
        apply_result = phase_apply()
        report["phases"]["apply"] = apply_result
        print(apply_result.get("stdout", ""))
        if not apply_result.get("ok"):
            print(json.dumps(report, indent=2))
            return 1

    if not args.skip_verify:
        print("=== Phase: verify ===")
        verify_result = phase_verify()
        report["phases"]["verify"] = verify_result
        missing = [m for m, ok in verify_result.get("migrations", {}).items() if not ok]
        if missing:
            print(f"  MISSING history: {missing}")
        for check in verify_result.get("checks", []):
            status = "OK" if check["ok"] else "FAIL"
            print(f"  {status} {check['migration']}: {check['sql'][:60]}...")
        if not verify_result.get("ok"):
            print(json.dumps(report, indent=2))
            return 1

    if args.probe_orchestrate:
        print("=== Phase: probe orchestrate-all ===")
        probe = phase_probe_orchestrate(args.swift, args.correlation_id)
        report["phases"]["probeOrchestrateAll"] = probe
        print(json.dumps(probe.get("result", probe), indent=2))
        if not probe.get("ok"):
            print(json.dumps(report, indent=2))
            return 1

    evidence_dir = REPO_ROOT / "deployments" / "sovereign_evidence" / "migrations"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    cid = args.correlation_id or datetime.now(timezone.utc).strftime("MIG-%Y%m%d%H%M%S")
    out = evidence_dir / f"migration-orchestration-{cid}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\n=== Migration orchestration complete ===\nEvidence: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
