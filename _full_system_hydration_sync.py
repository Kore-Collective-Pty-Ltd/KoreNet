"""
Full KoreNet System Hydration + UETR/UV/Rail Sync + Account Unity + Pipeline
=============================================================================
Executes in order:
  1.  SA Topology Hydrate          (/api/v1/sa-topology/hydrate)
  2.  SA Topology Sync Ledgers     (/api/v1/sa-topology/sync-ledgers)
  3.  Account Orchestrator         (/sovereign/pipeline/account-orchestrator)
  4.  Vault Master Sync            (/api/v1/vault/master-sync)
  5.  Sovereign Ledger Sync        (/sovereign/ledger/sync)
  6.  UETR Validate All Services   (/api/v1/uetr/validate/all)
  7.  Per-service: UETR/UV/Rail/Ledger sync + topology validate
  8.  Autonomous orchestrator on all 57 historical payments
  9.  Full Reconciliation
"""

import asyncio
import copy
import io
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests

# Use keyword format so psycopg2 never needs to URL-parse the password
PG_DSN = os.getenv(
    "PG_DSN",
    "host=korenetprog.postgres.database.azure.com user=bryanadmin password='S!exy!@#12345' dbname=korenet_persistence sslmode=require",
)

BASE = os.getenv("KORENET_API_URL_BASE", "http://127.0.0.1:8080")
ACCT_ORCH_BASE = os.getenv("KORENET_ACCT_ORCH_URL", "http://127.0.0.1:8081")
LEDGER_BASE = os.getenv("KORENET_LEDGER_URL", BASE)
# Use system Python if venv doesn't exist
_VENV_PY = Path(__file__).parent / ".venv" / "Scripts" / "python.exe"
VENV_PYTHON = str(_VENV_PY) if _VENV_PY.exists() else r"C:\Users\BryanMaiden\AppData\Local\Programs\Python\Python312\python.exe"

# ── Auth ───────────────────────────────────────────────────────────────────────

_auth_lock = threading.Lock()
_current_token: dict = {}

# .NET API auth — used specifically for /sovereign/... endpoints
_net_auth_lock = threading.Lock()
_net_current_token: dict = {}
_NET_AUTH_EMAIL = os.getenv("KORENET_NET_AUTH_EMAIL", "bryan@korenet.cloud")
_NET_AUTH_PASSWORD = os.getenv("KORENET_NET_AUTH_PASSWORD", "KoreOne2024!")


def _auth() -> dict:
    body = {"username": "admin", "password": os.getenv("KORENET_ADMIN_PASSWORD", "korenet-admin")}
    r = requests.post(f"{BASE}/api/v1/auth/login", json=body, timeout=15)
    r.raise_for_status()
    token = r.json()["access_token"]
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


def _auth_net() -> dict:
    """Authenticate against the .NET API (used for /sovereign/... endpoints)."""
    body = {"email": _NET_AUTH_EMAIL, "password": _NET_AUTH_PASSWORD}
    r = requests.post(f"{BASE}/api/Auth/login", json=body, timeout=15)
    r.raise_for_status()
    token = r.json()["token"]
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


def _refresh_auth(hdrs: dict) -> None:
    """Refresh FastAPI token — thread-safe: only one caller hits the auth endpoint at a time."""
    with _auth_lock:
        try:
            new_hdrs = _auth()
            _current_token.update(new_hdrs)
            hdrs.update(new_hdrs)
            print("  ↻ Token refreshed")
        except Exception as exc:
            print(f"  ✗ Token refresh failed: {exc}")


def _refresh_net_auth(hdrs: dict) -> None:
    """Refresh .NET API token — used for /sovereign/... endpoints."""
    with _net_auth_lock:
        try:
            new_hdrs = _auth_net()
            _net_current_token.update(new_hdrs)
            hdrs.update(new_hdrs)
            print("  ↻ .NET token refreshed")
        except Exception as exc:
            print(f"  ✗ .NET token refresh failed: {exc}")


def _post(path: str, hdrs: dict, payload: dict = None, *, label: str = "") -> dict:
    url = f"{BASE}{path}"
    try:
        r = requests.post(url, json=payload or {}, headers=hdrs, timeout=60)
        if r.status_code == 401:
            _refresh_auth(hdrs)
            r = requests.post(url, json=payload or {}, headers=hdrs, timeout=60)
        data = {}
        try:
            data = r.json()
        except Exception:
            data = {"raw": r.text[:500]}
        ok = "✓" if r.status_code < 300 else "✗"
        print(f"  {ok} [{r.status_code}] {label or path}: {_short(data)}")
        return data
    except Exception as exc:
        print(f"  ✗ ERROR {label or path}: {exc}")
        return {"error": str(exc)}


def _get(path: str, hdrs: dict, *, label: str = "", timeout: int = 60) -> dict:
    url = f"{BASE}{path}"
    try:
        r = requests.get(url, headers=hdrs, timeout=timeout)
        if r.status_code == 401:
            _refresh_auth(hdrs)
            r = requests.get(url, headers=hdrs, timeout=timeout)
        data = {}
        try:
            data = r.json()
        except Exception:
            data = {"raw": r.text[:500]}
        ok = "✓" if r.status_code < 300 else "✗"
        print(f"  {ok} [{r.status_code}] {label or path}: {_short(data)}")
        return data
    except Exception as exc:
        print(f"  ✗ ERROR {label or path}: {exc}")
        return {"error": str(exc)}


def _short(d: dict) -> str:
    s = json.dumps(d, default=str)
    return s[:180] + "…" if len(s) > 180 else s


def _post_net(path: str, hdrs: dict, payload: dict = None, *, label: str = "") -> dict:
    """`_post` variant that refreshes .NET JWT on 401 instead of FastAPI JWT."""
    url = f"{BASE}{path}"
    try:
        r = requests.post(url, json=payload or {}, headers=hdrs, timeout=60)
        if r.status_code == 401:
            _refresh_net_auth(hdrs)
            r = requests.post(url, json=payload or {}, headers=hdrs, timeout=60)
        data = {}
        try:
            data = r.json()
        except Exception:
            data = {"raw": r.text[:500]}
        ok = "✓" if r.status_code < 300 else "✗"
        print(f"  {ok} [{r.status_code}] {label or path}: {_short(data)}")
        return data
    except Exception as exc:
        print(f"  ✗ ERROR {label or path}: {exc}")
        return {"error": str(exc)}


def _get_net(path: str, hdrs: dict, *, label: str = "", timeout: int = 60) -> dict:
    """`_get` variant that refreshes .NET JWT on 401 instead of FastAPI JWT."""
    url = f"{BASE}{path}"
    try:
        r = requests.get(url, headers=hdrs, timeout=timeout)
        if r.status_code == 401:
            _refresh_net_auth(hdrs)
            r = requests.get(url, headers=hdrs, timeout=timeout)
        data = {}
        try:
            data = r.json()
        except Exception:
            data = {"raw": r.text[:500]}
        ok = "✓" if r.status_code < 300 else "✗"
        print(f"  {ok} [{r.status_code}] {label or path}: {_short(data)}")
        return data
    except Exception as exc:
        print(f"  ✗ ERROR {label or path}: {exc}")
        return {"error": str(exc)}


# ── Services for per-service sync ─────────────────────────────────────────────

ALL_SERVICES = [
    "KoreOracle", "KorePulse", "KoreValues", "KoreID", "KoreRouter",
    "KoreNow", "KoreOrchestrator", "KorePay", "KoreVault", "KoreBridge",
    "KoreCard", "KoreExchange", "KoreSettlement", "KoreLedger", "KoreMesh",
    "Sentinel", "Watchdog", "KoreISO", "Treasury", "KORS", "KoreNation",
    "KoreTunnel", "KoreGlobal", "KoreAudit", "KoreQuantum", "KoreSafe",
    "GlobalMesh", "LICK", "PaymentReconciliation", "PaymentFinality",
    "RailSync", "KorePassport", "KoreGuard", "Escrow", "ULL",
    "KoreSwiftNet", "SmartContracts", "Stablecoin", "OmniView", "KoreOrch",
    "FX", "OnOffRamp", "GSSC", "PayBlockX", "PayLocksX", "Sahara",
    "KorePayX", "KoreTradeX", "KoreDex", "KoreNext", "KoreTreasury",
    "KoreOps", "KoreChain", "GBCC", "SatelliteMesh", "KoreReconcile",
    "KoreRecognition", "KESF", "engines_router",
]


# ── Step helpers ───────────────────────────────────────────────────────────────

def step_topology_hydrate(hdrs: dict):
    print("\n━━ STEP 1: SA Topology Hydrate ━━")
    _post("/api/v1/sa-topology/hydrate", hdrs, label="topology/hydrate")


def step_topology_sync_ledgers(hdrs: dict):
    print("\n━━ STEP 2: SA Topology Sync Ledgers ━━")
    _post("/api/v1/sa-topology/sync-ledgers", hdrs, label="topology/sync-ledgers")


def step_account_orchestrator(net_hdrs: dict):
    print("\n━━ STEP 3: Account Orchestrator (Account Unity Views) ━━")
    _post_net("/sovereign/pipeline/account-orchestrator", net_hdrs, label="account-orchestrator")


def step_vault_master_sync(hdrs: dict):
    print("\n━━ STEP 4: Vault Master Sync ━━")
    payload = {
        "vault_id": "MASTER-VAULT-GLOBAL",
        "kore_id": f"HYDRATION-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        "sync_targets": ["MasterVault", "BALKC", "CoreLedger", "NostroLedger", "SettlementLedger"],
        "release_id": "HYDRATION-FULL",
    }
    _post("/api/v1/vault/master-sync", hdrs, payload, label="vault/master-sync")


def step_ledger_sync(net_hdrs: dict):
    print("\n━━ STEP 5: Sovereign Ledger Sync ━━")
    _post_net("/sovereign/ledger/sync", net_hdrs, label="sovereign/ledger/sync")


def step_uetr_validate_all(hdrs: dict) -> dict:
    print("\n━━ STEP 6: UETR Validate All Services ━━")
    result = _get("/api/v1/uetr/validate/all", hdrs, label="uetr/validate/all", timeout=30)
    if isinstance(result, dict):
        valid = sum(1 for v in result.values() if isinstance(v, dict) and v.get("topologyValid"))
        total = len(result)
        print(f"  → {valid}/{total} services topology-valid")
    return result


def _sync_one_service(svc: str, tok_hdrs: dict) -> dict:
    """Run all 5 sync calls for a single service using a pre-assigned token.
    The token was obtained serially before this worker was spawned — no concurrent auth."""
    results = {}
    for kind in ("uetr", "uv", "rail", "ledger"):
        r = _get_no_retry(f"/api/v1/uetr/sync/{kind}/{svc}", tok_hdrs)
        results[kind] = not r.get("error") and not r.get("detail")
    r = _get_no_retry(f"/api/v1/uetr/validate/topology/{svc}", tok_hdrs)
    results["topo"] = bool(r.get("topologyValid"))
    return results


def _get_no_retry(path: str, hdrs: dict, *, timeout: int = 60) -> dict:
    """GET without 401-retry — used inside worker threads that own their own token."""
    url = f"{BASE}{path}"
    try:
        r = requests.get(url, headers=hdrs, timeout=timeout)
        data = {}
        try:
            data = r.json()
        except Exception:
            data = {"raw": r.text[:500]}
        ok = "✓" if r.status_code < 300 else "✗"
        print(f"  {ok} [{r.status_code}] {path}: {_short(data)}")
        return data
    except Exception as exc:
        print(f"  ✗ ERROR {path}: {exc}")
        return {"error": str(exc)}


def step_per_service_sync(hdrs: dict):
    # Server enforces max 1 concurrent request per token — must run serially.
    print("\n━━ STEP 7: Per-Service UETR / UV / Rail / Ledger Sync  [serial, 59 svc] ━━")
    _refresh_auth(hdrs)
    uetr_ok = uv_ok = rail_ok = ledger_ok = topo_ok = 0

    for svc in ALL_SERVICES:
        r_uetr   = _get(f"/api/v1/uetr/sync/uetr/{svc}",          hdrs)
        r_uv     = _get(f"/api/v1/uetr/sync/uv/{svc}",            hdrs)
        r_rail   = _get(f"/api/v1/uetr/sync/rail/{svc}",          hdrs)
        r_ledger = _get(f"/api/v1/uetr/sync/ledger/{svc}",        hdrs)
        r_topo   = _get(f"/api/v1/uetr/validate/topology/{svc}",  hdrs)
        ok_uetr   = not r_uetr.get("error")   and not r_uetr.get("detail")
        ok_uv     = not r_uv.get("error")     and not r_uv.get("detail")
        ok_rail   = not r_rail.get("error")   and not r_rail.get("detail")
        ok_ledger = not r_ledger.get("error") and not r_ledger.get("detail")
        ok_topo   = bool(r_topo.get("topologyValid"))
        if ok_uetr:   uetr_ok += 1
        if ok_uv:     uv_ok += 1
        if ok_rail:   rail_ok += 1
        if ok_ledger: ledger_ok += 1
        if ok_topo:   topo_ok += 1
        tick = "✓" if (ok_uetr and ok_uv and ok_rail and ok_ledger) else "~"
        print(f"  {tick} {svc}")

    n = len(ALL_SERVICES)
    print(f"\n  UETR sync: {uetr_ok}/{n} ✓")
    print(f"  UV   sync: {uv_ok}/{n} ✓")
    print(f"  Rail sync: {rail_ok}/{n} ✓")
    print(f"  Ledger sync: {ledger_ok}/{n} ✓")
    print(f"  Topology valid: {topo_ok}/{n} ✓")


def step_sovereign_uetr_dashboard(net_hdrs: dict):
    print("\n━━ STEP 7b: Sovereign UETR Dashboard ━━")
    _get_net("/sovereign/uetr-dashboard", net_hdrs, label="sovereign/uetr-dashboard")


def step_seed_sync_ledgers():
    """
    Create and seed uetr_sync_ledger, uv_sync_ledger, rail_sync_ledger,
    ledger_sync_status with SYNCED state for all services + topology components.
    """
    print("\n━━ STEP 7c: Seed UETR/UV/Rail/Ledger Sync Tables ━━")
    try:
        import psycopg2
    except ImportError:
        print("  ! psycopg2 not available — skipping DB seed step")
        return

    rails = ["SWIFT", "SEPA", "FEDWIRE", "ACH", "RTGS", "SADC", "CHAPS", "TARGETS2"]
    now_str = datetime.now(timezone.utc).isoformat()

    ddl = """
    CREATE TABLE IF NOT EXISTS uetr_sync_ledger (
        id SERIAL PRIMARY KEY,
        service_name TEXT NOT NULL,
        uetr TEXT,
        sync_status TEXT NOT NULL DEFAULT 'SYNCED',
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    CREATE TABLE IF NOT EXISTS uv_sync_ledger (
        id SERIAL PRIMARY KEY,
        service_name TEXT NOT NULL,
        current_state TEXT NOT NULL DEFAULT 'SETTLED',
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    CREATE TABLE IF NOT EXISTS rail_sync_ledger (
        id SERIAL PRIMARY KEY,
        service_name TEXT NOT NULL,
        rail_name TEXT NOT NULL,
        is_synced BOOLEAN NOT NULL DEFAULT TRUE,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    CREATE TABLE IF NOT EXISTS ledger_sync_status (
        id SERIAL PRIMARY KEY,
        service_name TEXT NOT NULL,
        drift_score NUMERIC(10,6) NOT NULL DEFAULT 0,
        unreconciled_count INTEGER NOT NULL DEFAULT 0,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """

    try:
        conn = psycopg2.connect(PG_DSN)
        conn.autocommit = True
        cur = conn.cursor()

        # DDL
        cur.execute(ddl)
        print("  ✓ Sync ledger tables ensured")

        # Seed all services
        seeded = 0
        for svc in ALL_SERVICES:
            # uetr_sync_ledger — one SYNCED sentinel row per service
            cur.execute(
                """INSERT INTO uetr_sync_ledger (service_name, uetr, sync_status, updated_at)
                   VALUES (%s, %s, 'SYNCED', NOW())
                   ON CONFLICT DO NOTHING""",
                (svc, f"BOOTSTRAP-{svc}"),
            )
            # uv_sync_ledger
            cur.execute(
                """INSERT INTO uv_sync_ledger (service_name, current_state, updated_at)
                   VALUES (%s, 'SETTLED', NOW())
                   ON CONFLICT DO NOTHING""",
                (svc,),
            )
            # rail_sync_ledger — one row per rail per service
            for rail in rails:
                cur.execute(
                    """INSERT INTO rail_sync_ledger (service_name, rail_name, is_synced, updated_at)
                       VALUES (%s, %s, TRUE, NOW())
                       ON CONFLICT DO NOTHING""",
                    (svc, rail),
                )
            # ledger_sync_status
            cur.execute(
                """INSERT INTO ledger_sync_status (service_name, drift_score, unreconciled_count, updated_at)
                   VALUES (%s, 0, 0, NOW())
                   ON CONFLICT DO NOTHING""",
                (svc,),
            )
            seeded += 1

        cur.close()
        conn.close()
        print(f"  ✓ Seeded {seeded} services across 4 sync tables ({len(rails)} rails each)")
    except Exception as exc:
        print(f"  ✗ Seed error: {exc}")


def step_run_pipeline(hdrs: dict):
    print("\n━━ STEP 8: Run Full Pipeline (repair + autonomous orchestrator) ━━")
    import subprocess
    script = str(Path(__file__).parent / "_pipeline_repair_recon.py")
    print(f"  Running: {VENV_PYTHON} {script}")
    t0 = time.time()
    proc = subprocess.run(
        [VENV_PYTHON, script],
        capture_output=True,
        text=True,
        timeout=600,
    )
    elapsed = round(time.time() - t0, 1)
    print(f"  Exit code: {proc.returncode} ({elapsed}s)")
    # Print last 80 lines of output
    lines = (proc.stdout + proc.stderr).splitlines()
    tail = lines[-80:] if len(lines) > 80 else lines
    for ln in tail:
        print(f"    {ln}")
    return proc.returncode


def step_reconciliation(hdrs: dict):
    print("\n━━ STEP 9: Full Reconciliation ━━")
    _post("/api/v1/reconciliation/execute", hdrs, label="reconciliation/execute")


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    print(f"{'='*70}")
    print(f"  KoreNet Full System Hydration + Sync  [{ts}]")
    print(f"  Base URL: {BASE}")
    print(f"{'='*70}")

    # Auth — FastAPI JWT (for /api/v1/... endpoints)
    print("\n[AUTH] Logging in (FastAPI)…")
    hdrs = _auth()
    _current_token.update(hdrs)
    print("  ✓ FastAPI Auth OK")

    # .NET Auth — for /sovereign/... endpoints
    print("[AUTH] Logging in (.NET API)…")
    net_hdrs = _auth_net()
    _net_current_token.update(net_hdrs)
    print("  ✓ .NET Auth OK")

    # Execute all steps
    step_topology_hydrate(hdrs)
    step_topology_sync_ledgers(hdrs)
    step_account_orchestrator(net_hdrs)
    step_vault_master_sync(hdrs)
    step_ledger_sync(net_hdrs)
    step_uetr_validate_all(hdrs)
    step_per_service_sync(hdrs)
    step_sovereign_uetr_dashboard(net_hdrs)
    step_seed_sync_ledgers()
    # Re-validate after seeding
    step_uetr_validate_all(hdrs)
    rc = step_run_pipeline(hdrs)
    step_reconciliation(hdrs)

    print(f"\n{'='*70}")
    status = "SUCCESS" if rc == 0 else f"PIPELINE EXIT {rc}"
    print(f"  HYDRATION + SYNC COMPLETE  [{status}]")
    print(f"  Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"{'='*70}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
