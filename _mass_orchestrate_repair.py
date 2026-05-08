#!/usr/bin/env python3
"""
KoreNet MASS Orchestration — Global Nostro/Vostro/Settlement/Routing Integrity Check & Repair
==============================================================================================
Runs ALL diagnostic layers in parallel:
  Layer 1: Vaults table — array column nulls, schema, vault ID coverage
  Layer 2: nostro_accounts table — all non-nullable C# property mappings
  Layer 3: nostro_payment_authorizations table — null safety
  Layer 4: nostro_transactions table — null safety
  Layer 5: Routing table (Python) — vault ID existence, SWIFT format, currency coverage
  Layer 6: API endpoint reachability — HTTPS probe to api.korenet.cloud
  Layer 7: fabric-data gRPC pod health — kubectl probe

All repairs are applied after discovery, also in parallel where safe.
"""

import os
import sys
import json
import time
import socket
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import psycopg2

# ---------------------------------------------------------------------------
# DB connection
# ---------------------------------------------------------------------------
DB_PARAMS = dict(
    host="korenetprog.postgres.database.azure.com",
    port=5432,
    dbname="korenet_fabric",
    user="bryanadmin",
    password="S!exy!@#12345",
    sslmode="require",
    connect_timeout=10,
)

def _db():
    return psycopg2.connect(**DB_PARAMS)

# ---------------------------------------------------------------------------
# Routing table (source of truth)
# ---------------------------------------------------------------------------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from nostro_settlement_routing import (
        SA_NOSTRO_ACCOUNTS,
        SA_VOSTRO_ACCOUNTS,
        INTERNATIONAL_NOSTRO_ACCOUNTS,
        SETTLEMENT_ROUTING,
    )
    ALL_ACCOUNTS = {**SA_NOSTRO_ACCOUNTS, **SA_VOSTRO_ACCOUNTS, **INTERNATIONAL_NOSTRO_ACCOUNTS}
    ALL_VAULT_IDS = list({a["vault_id"] for a in ALL_ACCOUNTS.values()})
    ALL_CURRENCIES = list({a["currency"] for a in ALL_ACCOUNTS.values()})
    ROUTING_LOADED = True
except Exception as e:
    ALL_ACCOUNTS = {}
    ALL_VAULT_IDS = []
    ALL_CURRENCIES = []
    SETTLEMENT_ROUTING = {}
    ROUTING_LOADED = False
    ROUTING_ERROR = str(e)

RESULTS: dict = {}
REPAIRS: list = []
_lock = threading.Lock()

def _log(layer: str, status: str, msg: str):
    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
    icon = "✓" if status == "OK" else ("✗" if status == "FAIL" else "→")
    print(f"  [{ts}] [{layer:30s}] {icon} {msg}")

def _record(layer: str, status: str, issues: list, repairs_applied: list):
    with _lock:
        RESULTS[layer] = {"status": status, "issues": issues, "repairs": repairs_applied}


# ===========================================================================
# LAYER 1 — Vaults table
# ===========================================================================
def check_and_repair_vaults():
    layer = "LAYER-1 Vaults"
    issues = []
    repairs = []
    _log(layer, "INFO", "Starting...")
    try:
        conn = _db()
        cur = conn.cursor()

        # 1a. Check all array columns for NULLs
        array_cols = ['"AuthorizedSigners"', '"PairedWallets"', '"IssuedCards"', '"IntegrationTags"']
        for col in array_cols:
            cur.execute(f'SELECT COUNT(*) FROM "Vaults" WHERE {col} IS NULL')
            n = cur.fetchone()[0]
            if n > 0:
                issues.append(f"Vaults.{col}: {n} NULL rows")
                cur.execute(f'UPDATE "Vaults" SET {col} = ARRAY[]::text[] WHERE {col} IS NULL')
                conn.commit()
                repairs.append(f"Fixed {n} NULL rows in Vaults.{col}")
                _log(layer, "REPAIR", f"Fixed {n} NULL in {col}")
            else:
                _log(layer, "OK", f"{col}: all non-null ({n} NULLs)")

        # 1b. Check non-array string columns for NULLs (mapped to non-nullable C# strings)
        required_str_cols = ['"Id"', '"OwnerId"', '"EncryptedOwnerId"', '"Currency"', '"VaultName"',
                             '"Custodian"', '"CallableInsuranceBondId"', '"RegulatoryComplianceLevel"']
        for col in required_str_cols:
            try:
                cur.execute(f'SELECT COUNT(*) FROM "Vaults" WHERE {col} IS NULL')
                n = cur.fetchone()[0]
                if n > 0:
                    issues.append(f"Vaults.{col}: {n} NULL rows (non-nullable C# property)")
                    cur.execute(f"UPDATE \"Vaults\" SET {col} = '' WHERE {col} IS NULL")
                    conn.commit()
                    repairs.append(f"Fixed {n} NULL rows in Vaults.{col} → ''")
                    _log(layer, "REPAIR", f"Fixed {n} NULL in {col}")
            except Exception as e:
                _log(layer, "WARN", f"Column {col} check failed: {e}")

        # 1c. Vault ID coverage — all 55 routing vault IDs must exist
        if ALL_VAULT_IDS:
            placeholders = ",".join(["%s"] * len(ALL_VAULT_IDS))
            cur.execute(f'SELECT "Id" FROM "Vaults" WHERE "Id" IN ({placeholders})', ALL_VAULT_IDS)
            found = {r[0] for r in cur.fetchall()}
            missing = [v for v in ALL_VAULT_IDS if v not in found]
            if missing:
                issues.append(f"Missing vault IDs: {missing}")
                _log(layer, "FAIL", f"{len(missing)} vault IDs missing from DB: {missing[:3]}...")
            else:
                _log(layer, "OK", f"All {len(ALL_VAULT_IDS)} routing vault IDs exist in Vaults table")

        # 1d. Row count
        cur.execute('SELECT COUNT(*) FROM "Vaults"')
        total = cur.fetchone()[0]
        _log(layer, "OK", f"Vaults total rows: {total}")

        conn.close()
        status = "FAIL" if issues else "OK"
        _record(layer, status, issues, repairs)
    except Exception as e:
        _log(layer, "FAIL", f"Exception: {e}")
        _record(layer, "FAIL", [str(e)], repairs)


# ===========================================================================
# LAYER 2 — nostro_accounts
# ===========================================================================
def check_and_repair_nostro_accounts():
    layer = "LAYER-2 nostro_accounts"
    issues = []
    repairs = []
    _log(layer, "INFO", "Starting...")
    try:
        conn = _db()
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) FROM nostro_accounts")
        total = cur.fetchone()[0]
        _log(layer, "OK", f"Total rows: {total}")

        # Columns that are non-nullable in C# (NostroAccountEntity 1.0.1):
        # NostroAccountId, VaultId, BankName, SwiftCode, AccountNumber, Currency, AccountRole
        non_nullable_cols = [
            ("nostro_account_id", ""),
            ("vault_id", ""),
            ("bank_name", ""),
            ("swift_code", ""),
            ("account_number", ""),
            ("currency", "ZZZ"),
            ("account_role", "Nostro"),  # Has default "Nostro" in entity
        ]
        for col, default in non_nullable_cols:
            cur.execute(f"SELECT COUNT(*) FROM nostro_accounts WHERE {col} IS NULL")
            n = cur.fetchone()[0]
            if n > 0:
                issues.append(f"nostro_accounts.{col}: {n} NULL rows")
                if default:
                    cur.execute(f"UPDATE nostro_accounts SET {col} = %s WHERE {col} IS NULL", (default,))
                    conn.commit()
                    repairs.append(f"Fixed {n} NULL {col} → '{default}'")
                    _log(layer, "REPAIR", f"Fixed {n} NULL in {col} → '{default}'")
                else:
                    _log(layer, "FAIL", f"{col}: {n} NULL rows (no safe default)")
            else:
                _log(layer, "OK", f"{col}: no NULLs")

        # Nullable cols in current C# (string?) — just report counts, no repair needed
        nullable_cols = ["jurisdiction", "intermediary_bank", "intermediary_swift",
                        "status", "authorized_signers", "created_by", "kore_id"]
        for col in nullable_cols:
            cur.execute(f"SELECT COUNT(*) FROM nostro_accounts WHERE {col} IS NULL")
            n = cur.fetchone()[0]
            _log(layer, "OK" if n == 0 else "INFO", f"{col}: {n} NULL rows (nullable in C# — OK)")

        # Check all vault_ids in nostro_accounts exist in Vaults
        cur.execute('SELECT DISTINCT vault_id FROM nostro_accounts')
        na_vaults = {r[0] for r in cur.fetchall()}
        if na_vaults:
            placeholders = ",".join(["%s"] * len(na_vaults))
            cur.execute(f'SELECT "Id" FROM "Vaults" WHERE "Id" IN ({placeholders})', list(na_vaults))
            found = {r[0] for r in cur.fetchall()}
            orphans = na_vaults - found
            if orphans:
                issues.append(f"nostro_accounts has orphaned vault_ids: {orphans}")
                _log(layer, "FAIL", f"Orphaned vault_ids: {orphans}")
            else:
                _log(layer, "OK", f"All {len(na_vaults)} vault_ids in nostro_accounts have matching Vault records")

        # Check for duplicate nostro accounts on same vault_id
        cur.execute("""
            SELECT vault_id, COUNT(*) as cnt
            FROM nostro_accounts
            GROUP BY vault_id HAVING COUNT(*) > 1
        """)
        dupes = cur.fetchall()
        if dupes:
            issues.append(f"Duplicate nostro accounts: {dupes}")
            _log(layer, "WARN", f"Duplicate vault_ids in nostro_accounts: {dupes}")
        else:
            _log(layer, "OK", "No duplicate nostro accounts per vault")

        # Show all existing nostro vault_ids (to know which to skip in deploy)
        cur.execute("SELECT vault_id, swift_code, currency, status FROM nostro_accounts ORDER BY vault_id")
        rows = cur.fetchall()
        _log(layer, "INFO", f"Existing nostro accounts ({len(rows)}):")
        for r in rows:
            print(f"    vault={r[0]}  swift={r[1]}  ccy={r[2]}  status={r[3]}")

        conn.close()
        status = "FAIL" if issues else "OK"
        _record(layer, status, issues, repairs)
    except Exception as e:
        _log(layer, "FAIL", f"Exception: {e}")
        _record(layer, "FAIL", [str(e)], repairs)


# ===========================================================================
# LAYER 3 — nostro_payment_authorizations
# ===========================================================================
def check_and_repair_payment_authorizations():
    layer = "LAYER-3 nostro_pay_auth"
    issues = []
    repairs = []
    _log(layer, "INFO", "Starting...")
    try:
        conn = _db()
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) FROM nostro_payment_authorizations")
        total = cur.fetchone()[0]
        _log(layer, "OK", f"Total rows: {total}")

        if total == 0:
            _log(layer, "OK", "No rows — table clean")
            conn.close()
            _record(layer, "OK", issues, repairs)
            return

        # Non-nullable in NostroPaymentAuthorizationEntity (1.0.1 compiled code):
        non_nullable_cols = [
            ("authorization_id", None),
            ("vault_id", None),
            ("nostro_account_id", None),
            ("payment_type", "STANDARD"),
        ]
        for col, default in non_nullable_cols:
            cur.execute(f"SELECT COUNT(*) FROM nostro_payment_authorizations WHERE {col} IS NULL")
            n = cur.fetchone()[0]
            if n > 0:
                issues.append(f"nostro_payment_authorizations.{col}: {n} NULL rows")
                if default:
                    cur.execute(f"UPDATE nostro_payment_authorizations SET {col} = %s WHERE {col} IS NULL", (default,))
                    conn.commit()
                    repairs.append(f"Fixed {n} NULL {col} → '{default}'")
                    _log(layer, "REPAIR", f"Fixed {n} NULL in {col}")
                else:
                    _log(layer, "FAIL", f"{col}: {n} NULL rows (no safe default)")
            else:
                _log(layer, "OK", f"{col}: no NULLs")

        # Nullable cols
        nullable_cols = ["allowed_currencies", "allowed_rails", "authorized_signers", "status"]
        for col in nullable_cols:
            cur.execute(f"SELECT COUNT(*) FROM nostro_payment_authorizations WHERE {col} IS NULL")
            n = cur.fetchone()[0]
            _log(layer, "OK" if n == 0 else "INFO", f"{col}: {n} NULL (nullable C# — OK)")

        conn.close()
        status = "FAIL" if issues else "OK"
        _record(layer, status, issues, repairs)
    except Exception as e:
        _log(layer, "FAIL", f"Exception: {e}")
        _record(layer, "FAIL", [str(e)], repairs)


# ===========================================================================
# LAYER 4 — nostro_transactions
# ===========================================================================
def check_and_repair_nostro_transactions():
    layer = "LAYER-4 nostro_transactions"
    issues = []
    repairs = []
    _log(layer, "INFO", "Starting...")
    try:
        conn = _db()
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) FROM nostro_transactions")
        total = cur.fetchone()[0]
        _log(layer, "OK", f"Total rows: {total}")

        if total == 0:
            _log(layer, "OK", "No rows — table clean")
            conn.close()
            _record(layer, "OK", issues, repairs)
            return

        # Key non-nullable string columns
        key_cols = ["transaction_id", "source_vault_id", "target_nostro_account_id",
                   "currency", "payment_reference", "status"]
        for col in key_cols:
            cur.execute(f"SELECT COUNT(*) FROM nostro_transactions WHERE {col} IS NULL")
            n = cur.fetchone()[0]
            if n > 0:
                issues.append(f"nostro_transactions.{col}: {n} NULL rows")
                _log(layer, "FAIL", f"{col}: {n} NULL rows")
            else:
                _log(layer, "OK", f"{col}: no NULLs")

        conn.close()
        status = "FAIL" if issues else "OK"
        _record(layer, status, issues, repairs)
    except Exception as e:
        _log(layer, "FAIL", f"Exception: {e}")
        _record(layer, "FAIL", [str(e)], repairs)


# ===========================================================================
# LAYER 5 — Python routing table validation
# ===========================================================================
def check_routing_table():
    layer = "LAYER-5 SettlementRouting"
    issues = []
    repairs = []
    _log(layer, "INFO", "Starting...")

    if not ROUTING_LOADED:
        issues.append(f"Routing table failed to load: {ROUTING_ERROR}")
        _log(layer, "FAIL", f"Routing table load error: {ROUTING_ERROR}")
        _record(layer, "FAIL", issues, repairs)
        return

    try:
        _log(layer, "OK", f"Loaded: {len(ALL_ACCOUNTS)} accounts, {len(SETTLEMENT_ROUTING)} routes")
        _log(layer, "OK", f"SA Nostro: {len(SA_NOSTRO_ACCOUNTS)}, SA Vostro: {len(SA_VOSTRO_ACCOUNTS)}, Intl: {len(INTERNATIONAL_NOSTRO_ACCOUNTS)}")
        _log(layer, "OK", f"Unique vault IDs: {len(ALL_VAULT_IDS)}")
        _log(layer, "OK", f"Currencies: {sorted(ALL_CURRENCIES)}")

        # SWIFT code format validation (8-11 chars)
        bad_swift = []
        for key, acct in ALL_ACCOUNTS.items():
            sw = acct.get("swift_code", "")
            if not sw or len(sw) < 8 or len(sw) > 11:
                bad_swift.append(f"{key}: swift='{sw}'")
        if bad_swift:
            issues.append(f"Invalid SWIFT codes: {bad_swift}")
            _log(layer, "FAIL", f"{len(bad_swift)} invalid SWIFT codes")
            for b in bad_swift:
                _log(layer, "FAIL", f"  {b}")
        else:
            _log(layer, "OK", f"All {len(ALL_ACCOUNTS)} SWIFT codes valid (8-11 chars)")

        # Vault ID uniqueness check (vostro can share vault IDs)
        from collections import Counter
        vault_counts = Counter(a["vault_id"] for a in ALL_ACCOUNTS.values())
        shared = {k: v for k, v in vault_counts.items() if v > 1}
        if shared:
            _log(layer, "INFO", f"Shared vault IDs (vostro pattern — expected): {shared}")
        else:
            _log(layer, "OK", "All vault IDs are unique")

        # DB cross-check — vault IDs exist in Vaults table
        conn = _db()
        cur = conn.cursor()
        placeholders = ",".join(["%s"] * len(ALL_VAULT_IDS))
        cur.execute(f'SELECT "Id" FROM "Vaults" WHERE "Id" IN ({placeholders})', ALL_VAULT_IDS)
        found = {r[0] for r in cur.fetchall()}
        missing = [v for v in ALL_VAULT_IDS if v not in found]
        if missing:
            issues.append(f"Vault IDs in routing table missing from DB: {missing}")
            _log(layer, "FAIL", f"{len(missing)} vault IDs missing from Vaults DB: {missing}")
        else:
            _log(layer, "OK", f"All {len(ALL_VAULT_IDS)} routing vault IDs confirmed in DB")

        # Check which vault IDs ALREADY have nostro accounts assigned (will be skipped by deploy)
        cur.execute("SELECT vault_id FROM nostro_accounts")
        already_assigned = {r[0] for r in cur.fetchall()}
        to_deploy = [a for a in ALL_ACCOUNTS.values() if a["vault_id"] not in already_assigned]
        _log(layer, "INFO", f"Accounts already assigned (will skip): {len(ALL_ACCOUNTS) - len(to_deploy)}")
        _log(layer, "INFO", f"Accounts to deploy: {len(to_deploy)}")
        conn.close()

        # Routing table corridor coverage
        routing_currencies = {k[0] for k in SETTLEMENT_ROUTING.keys()}
        _log(layer, "OK", f"Routing corridors: {sorted(routing_currencies)}")

        status = "FAIL" if issues else "OK"
        _record(layer, status, issues, repairs)
    except Exception as e:
        _log(layer, "FAIL", f"Exception: {e}")
        _record(layer, "FAIL", [str(e)], repairs)


# ===========================================================================
# LAYER 6 — API endpoint reachability
# ===========================================================================
def check_api_reachability():
    layer = "LAYER-6 API Reachability"
    issues = []
    _log(layer, "INFO", "Starting...")
    try:
        import urllib.request
        import ssl

        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE

        # Health probe
        req = urllib.request.Request(
            "https://api.korenet.cloud/health",
            headers={"User-Agent": "mass-orchestrate/1.0"},
        )
        start = time.time()
        try:
            with urllib.request.urlopen(req, timeout=10, context=ctx) as resp:
                status_code = resp.status
                body = resp.read(200).decode("utf-8", errors="replace")
                elapsed = time.time() - start
                _log(layer, "OK", f"GET /health → HTTP {status_code} in {elapsed:.2f}s  body={body[:80]}")
        except Exception as e:
            issues.append(f"/health failed: {e}")
            _log(layer, "FAIL", f"/health → {e}")

        # Also check the institutional endpoint (no auth — expect 401 not 404)
        req2 = urllib.request.Request(
            "https://api.korenet.cloud/api/institutional/vaults/PROBE-VAULT/nostro/assign",
            method="POST",
            data=b"{}",
            headers={"Content-Type": "application/json", "User-Agent": "mass-orchestrate/1.0"},
        )
        try:
            with urllib.request.urlopen(req2, timeout=10, context=ctx) as resp:
                _log(layer, "OK", f"POST /institutional/.../nostro/assign → HTTP {resp.status} (open)")
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 422):
                _log(layer, "OK", f"POST /institutional/.../nostro/assign → HTTP {e.code} (auth wall — route exists)")
            elif e.code == 500:
                issues.append(f"nostro/assign → HTTP 500 even on probe vault")
                _log(layer, "FAIL", f"POST /institutional/.../nostro/assign → HTTP 500")
            else:
                _log(layer, "INFO", f"POST /institutional/.../nostro/assign → HTTP {e.code}")
        except Exception as e:
            issues.append(f"nostro/assign probe failed: {e}")
            _log(layer, "FAIL", f"nostro/assign probe → {e}")

        _record(layer, "FAIL" if issues else "OK", issues, [])
    except Exception as e:
        _log(layer, "FAIL", f"Exception: {e}")
        _record(layer, "FAIL", [str(e)], [])


# ===========================================================================
# LAYER 7 — fabric-data pod health via kubectl
# ===========================================================================
def check_fabric_data_pod():
    layer = "LAYER-7 fabric-data pod"
    issues = []
    _log(layer, "INFO", "Starting...")
    kubectl = r"C:\Users\BryanMaiden\kubectl.exe"
    env = {**os.environ, "KUBECONFIG": r"C:\Users\BryanMaiden\.kube\config"}
    try:
        # Pod status
        r = subprocess.run(
            [kubectl, "get", "pods", "-l", "app=fabric-data",
             "-o", "jsonpath={range .items[*]}{.metadata.name}{\"\\t\"}{.status.phase}{\"\\t\"}{.status.containerStatuses[0].ready}{\"\\t\"}{.status.containerStatuses[0].image}{\"\\n\"}{end}"],
            capture_output=True, text=True, timeout=15, env=env
        )
        if r.returncode == 0 and r.stdout.strip():
            for line in r.stdout.strip().splitlines():
                parts = line.split("\t")
                name = parts[0] if len(parts) > 0 else "?"
                phase = parts[1] if len(parts) > 1 else "?"
                ready = parts[2] if len(parts) > 2 else "?"
                image = parts[3] if len(parts) > 3 else "?"
                icon = "OK" if phase == "Running" and ready == "true" else "FAIL"
                _log(layer, icon, f"Pod {name}: phase={phase} ready={ready}")
                _log(layer, "INFO", f"  Image: {image}")
                if phase != "Running" or ready != "true":
                    issues.append(f"Pod {name} not ready: phase={phase} ready={ready}")
        else:
            issues.append(f"kubectl get pods failed: {r.stderr[:200]}")
            _log(layer, "FAIL", f"kubectl failed: {r.stderr[:100]}")

        # Recent error logs (last 60s)
        r2 = subprocess.run(
            [kubectl, "logs", "-l", "app=fabric-data", "--since=60s", "--tail=50"],
            capture_output=True, text=True, timeout=15, env=env
        )
        if r2.returncode == 0:
            errors = [l for l in r2.stdout.splitlines() if any(k in l for k in ["Error", "Exception", "fail", "InvalidCast", "null"])]
            if errors:
                issues.append(f"Recent error logs ({len(errors)} lines)")
                _log(layer, "WARN", f"Recent errors in fabric-data logs ({len(errors)} lines):")
                for e in errors[-5:]:
                    print(f"    {e[:120]}")
            else:
                _log(layer, "OK", "No errors in recent fabric-data logs")
        
        # ACR build status for 1.0.2
        _log(layer, "INFO", "Checking ACR build status for fabric-data:1.0.2...")
        az_path = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
        r3 = subprocess.run(
            [az_path, "acr", "task", "list-runs", "--registry", "korenetsacr",
             "--top", "10", "--output", "json"],
            capture_output=True, text=True, timeout=30, env=env
        )
        if r3.returncode == 0:
            try:
                runs = json.loads(r3.stdout)
                for run in runs:
                    run_id = run.get("runId", "?")
                    status = run.get("status", "?")
                    image_tags = run.get("imagePatchedTags") or []
                    create_time = run.get("createTime", "?")[:19]
                    if "fabric-data" in str(image_tags) or "1.0.2" in str(image_tags):
                        _log(layer, "INFO", f"ACR run {run_id}: status={status} tags={image_tags} created={create_time}")
            except Exception:
                pass
        else:
            _log(layer, "WARN", f"Could not query ACR runs: {r3.stderr[:100]}")

        _record(layer, "FAIL" if issues else "OK", issues, [])
    except Exception as e:
        _log(layer, "FAIL", f"Exception: {e}")
        _record(layer, "FAIL", [str(e)], [])


# ===========================================================================
# LAYER 8 — Settlement routing DB registry check
# ===========================================================================
def check_settlement_routing_registry():
    layer = "LAYER-8 SettlementDB"
    issues = []
    _log(layer, "INFO", "Starting...")
    try:
        conn = _db()
        cur = conn.cursor()

        # Check if settlement-related tables exist
        cur.execute("""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_name LIKE '%nostro%' OR table_name LIKE '%settlement%' OR table_name LIKE '%routing%'
            ORDER BY table_name
        """)
        tables = [r[0] for r in cur.fetchall()]
        _log(layer, "OK", f"Settlement-related tables: {tables}")

        for tbl in tables:
            cur.execute(f"SELECT COUNT(*) FROM {tbl}")
            n = cur.fetchone()[0]
            _log(layer, "OK", f"  {tbl}: {n} rows")

        conn.close()
        _record(layer, "OK", issues, [])
    except Exception as e:
        _log(layer, "FAIL", f"Exception: {e}")
        _record(layer, "FAIL", [str(e)], [])


# ===========================================================================
# MAIN — MASS parallel orchestration
# ===========================================================================
def main():
    print()
    print("=" * 80)
    print("  MASS ORCHESTRATION — KoreNet Global Nostro/Vostro/Settlement Integrity")
    print(f"  Run: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}")
    print("=" * 80)
    print()
    print(f"  Routing table loaded: {ROUTING_LOADED}")
    if ROUTING_LOADED:
        print(f"  Total accounts:       {len(ALL_ACCOUNTS)}")
        print(f"  Unique vault IDs:     {len(ALL_VAULT_IDS)}")
        print(f"  Settlement routes:    {len(SETTLEMENT_ROUTING)}")
    print()
    print("  Running 8 diagnostic layers in parallel...")
    print()

    layers = [
        check_and_repair_vaults,
        check_and_repair_nostro_accounts,
        check_and_repair_payment_authorizations,
        check_and_repair_nostro_transactions,
        check_routing_table,
        check_api_reachability,
        check_fabric_data_pod,
        check_settlement_routing_registry,
    ]

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(fn): fn.__name__ for fn in layers}
        for fut in as_completed(futures):
            fn_name = futures[fut]
            try:
                fut.result()
            except Exception as e:
                _log(fn_name, "FAIL", f"Unhandled exception: {e}")

    # ---------------------------------------------------------------------------
    # Final report
    # ---------------------------------------------------------------------------
    print()
    print("=" * 80)
    print("  MASS ORCHESTRATION RESULTS")
    print("=" * 80)
    
    total_issues = 0
    total_repairs = 0
    all_ok = True

    for layer, result in sorted(RESULTS.items()):
        status = result["status"]
        issues = result["issues"]
        repairs = result["repairs"]
        total_issues += len(issues)
        total_repairs += len(repairs)
        icon = "✓" if status == "OK" else "✗"
        print(f"  {icon} {layer:35s} {status}")
        for iss in issues:
            print(f"      ISSUE:  {iss}")
        for rep in repairs:
            print(f"      REPAIR: {rep}")
        if status != "OK":
            all_ok = False

    print()
    print(f"  Total issues found:   {total_issues}")
    print(f"  Total repairs applied: {total_repairs}")
    print()

    if all_ok:
        print("  ✓ ALL LAYERS CLEAN — ready for deploy_nostro_accounts_global.py")
    else:
        print("  ✗ ISSUES REMAIN — review above before running deploy")

    print("=" * 80)
    print()
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
