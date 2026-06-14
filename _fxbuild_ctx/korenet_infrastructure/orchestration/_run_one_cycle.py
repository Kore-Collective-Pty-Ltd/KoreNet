"""Run one cycle of the SovereignStackUnifiedOrchestrator from inside the cluster pod."""
import asyncio
import hashlib
import logging
import os

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

DB_HOST = "korenetprog.postgres.database.azure.com"
DB_USER = "bryanadmin"
DB_PASS = "S!exy!@#12345"
DB_NAME = "korenet_fabric"

PG_KW = dict(host=DB_HOST, port=5432, user=DB_USER, password=DB_PASS, ssl="require")


async def _conn(db=DB_NAME):
    import asyncpg
    return await asyncpg.connect(database=db, **PG_KW)


# ── connectivity test ───────────────────────────────────────────────────
async def test_connections():
    import asyncpg
    for db in [DB_NAME, "postgres"]:
        print(f"Testing connection to {db}...", end=" ", flush=True)
        try:
            c = await asyncpg.connect(database=db, **PG_KW, timeout=10)
            await c.close()
            print("OK")
        except Exception as e:
            print(f"FAIL: {e}")


# ── migrations ──────────────────────────────────────────────────────────
async def run_migration():
    COLUMNS = [
        ("settlement_status",  "TEXT NOT NULL DEFAULT 'PENDING'"),
        ("ledger_truth",       "TEXT NOT NULL DEFAULT 'UNVERIFIED'"),
        ("finality_at",        "TIMESTAMPTZ"),
        ("reconciled_at",      "TIMESTAMPTZ"),
        ("reconciliation_ref", "TEXT"),
        ("settlement_cycle",   "TEXT"),
        ("ledger_hash",        "TEXT"),
    ]
    conn = await _conn()
    applied = []
    try:
        for col, defn in COLUMNS:
            exists = await conn.fetchval(
                "SELECT EXISTS(SELECT 1 FROM information_schema.columns "
                "WHERE table_name='transaction_legs' AND column_name=$1)", col)
            if not exists:
                await conn.execute(f"ALTER TABLE transaction_legs ADD COLUMN {col} {defn}")
                applied.append(col)
    finally:
        await conn.close()
    return {"applied": applied, "status": "OK"}


# ── settlement finalisation ─────────────────────────────────────────────
async def run_settlement_finalisation():
    conn = await _conn()
    try:
        finalized = await conn.fetch("""
            UPDATE transaction_legs
            SET settlement_status = 'FINALIZED',
                finality_at       = NOW(),
                ledger_truth      = 'VERIFIED'
            WHERE settlement_status = 'SETTLED'
              AND finality_at IS NULL
              AND created_at < NOW() - INTERVAL '5 minutes'
            RETURNING id
        """)
        return {"finalized_legs": len(finalized)}
    finally:
        await conn.close()


# ── reconciliation ──────────────────────────────────────────────────────
async def run_reconciliation():
    conn = await _conn()
    try:
        reconciled = await conn.fetch("""
            UPDATE transaction_legs
            SET reconciled_at    = NOW(),
                settlement_cycle = 'T0'
            WHERE finality_at IS NOT NULL
              AND reconciled_at IS NULL
              AND settlement_status IN ('FINALIZED','SETTLED')
            RETURNING id
        """)
        return {"reconciled_legs": len(reconciled)}
    finally:
        await conn.close()


# ── ledger truth anchoring ──────────────────────────────────────────────
async def run_ledger_truth():
    conn = await _conn()
    try:
        rows = await conn.fetch("""
            SELECT id, transaction_id, settlement_status, finality_at
            FROM transaction_legs
            WHERE settlement_status = 'FINALIZED'
              AND (ledger_hash IS NULL OR ledger_hash = '')
            LIMIT 500
        """)
        for row in rows:
            h = hashlib.sha256(
                f"{row['transaction_id']}:{row['settlement_status']}:{row['finality_at']}".encode()
            ).hexdigest()
            await conn.execute(
                "UPDATE transaction_legs SET ledger_hash=$1, ledger_truth='ANCHORED' WHERE id=$2",
                h, row["id"]
            )
        return {"anchored": len(rows)}
    finally:
        await conn.close()


# ── UETR backfill ───────────────────────────────────────────────────────
async def run_uetr_backfill():
    import asyncpg
    for db in [DB_NAME, "postgres"]:
        try:
            conn = await asyncpg.connect(database=db, **PG_KW, timeout=10)
            try:
                for tbl in ['"Transactions"', "transactions"]:
                    try:
                        result = await conn.execute(f"""
                            UPDATE {tbl}
                            SET "Uetr" = 'urn:uuid:' || gen_random_uuid()::text
                            WHERE ("Uetr" IS NULL OR "Uetr" = '')
                        """)
                        return {"db": db, "table": tbl, "result": result}
                    except asyncpg.UndefinedTableError:
                        continue
                    except asyncpg.UndefinedColumnError:
                        # Try lowercase column
                        try:
                            result = await conn.execute(f"""
                                UPDATE {tbl}
                                SET uetr = 'urn:uuid:' || gen_random_uuid()::text
                                WHERE (uetr IS NULL OR uetr = '')
                            """)
                            return {"db": db, "table": tbl, "result": result}
                        except Exception:
                            continue
            finally:
                await conn.close()
        except Exception:
            continue
    return {"result": "no Transactions table found in any DB"}


# ── settlement backfill (payment_status_view → transaction_legs) ────────
async def run_settlement_sync():
    """Sync settlement_status from settlement.payment_status_view into transaction_legs."""
    conn = await _conn()
    try:
        # Check if settlement schema and view exist
        has_view = await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
            "WHERE table_schema='settlement' AND table_name='payment_status_view')")
        if not has_view:
            return {"status": "SKIPPED", "reason": "settlement.payment_status_view not found"}

        # Sync: update transaction_legs.settlement_status from the view
        updated = await conn.execute("""
            UPDATE transaction_legs tl
            SET settlement_status = psv.settlement_status
            FROM settlement.payment_status_view psv
            WHERE psv.payment_id::text = tl.transaction_id::text
              AND tl.settlement_status != psv.settlement_status
              AND psv.settlement_status IS NOT NULL
        """)
        return {"status": "OK", "synced": updated}
    finally:
        await conn.close()


# ── ISIN validation ─────────────────────────────────────────────────────
async def run_isin_validation():
    conn = await _conn()
    try:
        exists = await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables WHERE table_name='ncd_issuances')")
        if not exists:
            return {"status": "SKIPPED", "reason": "ncd_issuances not found"}
        rows = await conn.fetchrow(
            "SELECT COUNT(*) as n FROM ncd_issuances WHERE isin_validated IS NULL")
        return {"pending_validation": rows["n"]}
    finally:
        await conn.close()


# ── main ────────────────────────────────────────────────────────────────
async def main():
    await test_connections()
    print("\n=== SovereignStackUnifiedOrchestrator — Single Cycle ===\n")

    domains = [
        ("migrations",              run_migration()),
        ("settlement_sync",         run_settlement_sync()),
        ("settlement_finalisation", run_settlement_finalisation()),
        ("reconciliation",          run_reconciliation()),
        ("ledger_truth",            run_ledger_truth()),
        ("uetr_backfill",           run_uetr_backfill()),
        ("isin_validation",         run_isin_validation()),
    ]

    results = await asyncio.gather(*[coro for _, coro in domains], return_exceptions=True)
    for (name, _), result in zip(domains, results):
        if isinstance(result, Exception):
            print(f"  {name:35s} ERROR: {result}")
        else:
            print(f"  {name:35s} OK: {result}")

    print("\n=== Cycle complete ===\n")


asyncio.run(main())


# Use korenet_fabric as the primary
os.environ["KORENET_PG_CONNECTION_STRING"] = (
    f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:5432/korenet_fabric?sslmode=require"
)
os.environ["SOVEREIGN_ORCHESTRATOR_CYCLE_S"] = "60"
os.environ["LICK_HMAC_KEY"] = "korenet-sovereign-lick-hmac-2026"

# ── inline migration runner ─────────────────────────────────────────────
async def run_migration():
    """Apply missing columns to transaction_legs."""
    import asyncpg
    dsn = os.environ["KORENET_PG_CONNECTION_STRING"]
    COLUMNS = [
        ("settlement_status",   "TEXT NOT NULL DEFAULT 'PENDING'"),
        ("ledger_truth",        "TEXT NOT NULL DEFAULT 'UNVERIFIED'"),
        ("finality_at",         "TIMESTAMPTZ"),
        ("reconciled_at",       "TIMESTAMPTZ"),
        ("reconciliation_ref",  "TEXT"),
        ("settlement_cycle",    "TEXT"),
        ("ledger_hash",         "TEXT"),
        ("updated_at",          "TIMESTAMPTZ DEFAULT NOW()"),
    ]
    conn = await asyncpg.connect(dsn)
    applied = []
    try:
        for col, defn in COLUMNS:
            exists = await conn.fetchval(
                "SELECT EXISTS(SELECT 1 FROM information_schema.columns "
                "WHERE table_name='transaction_legs' AND column_name=$1)", col)
            if not exists:
                await conn.execute(f"ALTER TABLE transaction_legs ADD COLUMN {col} {defn}")
                applied.append(col)
    finally:
        await conn.close()
    return {"applied": applied, "status": "OK"}

# ── settlement finalisation ─────────────────────────────────────────────
async def run_settlement_finalisation():
    import asyncpg
    conn = await asyncpg.connect(os.environ["KORENET_PG_CONNECTION_STRING"])
    try:
        finalized = await conn.fetch("""
            UPDATE transaction_legs
            SET settlement_status = 'FINALIZED',
                finality_at       = NOW(),
                ledger_truth      = 'VERIFIED',
                updated_at        = NOW()
            WHERE settlement_status = 'SETTLED'
              AND finality_at IS NULL
              AND created_at < NOW() - INTERVAL '5 minutes'
            RETURNING id
        """)
        return {"finalized_legs": len(finalized)}
    finally:
        await conn.close()

# ── reconciliation ──────────────────────────────────────────────────────
async def run_reconciliation():
    import asyncpg
    conn = await asyncpg.connect(os.environ["KORENET_PG_CONNECTION_STRING"])
    try:
        reconciled = await conn.fetch("""
            UPDATE transaction_legs
            SET reconciled_at    = NOW(),
                settlement_cycle = 'T0',
                updated_at       = NOW()
            WHERE finality_at IS NOT NULL
              AND reconciled_at IS NULL
              AND settlement_status IN ('FINALIZED','SETTLED')
            RETURNING id
        """)
        return {"reconciled_legs": len(reconciled)}
    finally:
        await conn.close()

# ── ledger truth anchoring ──────────────────────────────────────────────
async def run_ledger_truth():
    import asyncpg, hashlib
    conn = await asyncpg.connect(os.environ["KORENET_PG_CONNECTION_STRING"])
    try:
        rows = await conn.fetch("""
            SELECT id, transaction_id, settlement_status, finality_at
            FROM transaction_legs
            WHERE settlement_status = 'FINALIZED'
              AND (ledger_hash IS NULL OR ledger_hash = '')
            LIMIT 500
        """)
        for row in rows:
            h = hashlib.sha256(
                f"{row['transaction_id']}:{row['settlement_status']}:{row['finality_at']}".encode()
            ).hexdigest()
            await conn.execute(
                "UPDATE transaction_legs SET ledger_hash=$1, ledger_truth='ANCHORED', updated_at=NOW() WHERE id=$2",
                h, row["id"]
            )
        return {"anchored": len(rows)}
    finally:
        await conn.close()

# ── UETR backfill ───────────────────────────────────────────────────────
async def run_uetr_backfill():
    import asyncpg
    # Try both postgres and korenet_fabric databases for Transactions table
    for db in ["postgres", "korenet_fabric"]:
        dsn = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:5432/{db}?sslmode=require"
        try:
            conn = await asyncpg.connect(dsn, timeout=10)
            try:
                count = await conn.fetchval("""
                    SELECT COUNT(*) FROM information_schema.tables
                    WHERE table_name = 'Transactions' OR table_name = 'transactions'
                """)
                if not count:
                    await conn.close()
                    continue
                # Try quoted and unquoted
                for tbl in ['"Transactions"', 'transactions']:
                    try:
                        updated = await conn.execute(f"""
                            UPDATE {tbl} SET "Uetr" = 'urn:uuid:' || gen_random_uuid()::text
                            WHERE ("Uetr" IS NULL OR "Uetr" = '')
                              AND id IS NOT NULL
                        """)
                        await conn.close()
                        return {"db": db, "table": tbl, "result": updated}
                    except Exception:
                        pass
                await conn.close()
            except Exception as e:
                await conn.close()
                return {"db": db, "error": str(e)}
        except Exception as e:
            continue
    return {"result": "no Transactions table found"}

# ── ISIN validation ─────────────────────────────────────────────────────
async def run_isin_validation():
    import asyncpg
    conn = await asyncpg.connect(os.environ["KORENET_PG_CONNECTION_STRING"])
    try:
        exists = await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables WHERE table_name='ncd_issuances')")
        if not exists:
            return {"status": "SKIPPED", "reason": "ncd_issuances not found"}
        rows = await conn.fetch(
            "SELECT COUNT(*) as n FROM ncd_issuances WHERE isin_validated IS NULL")
        return {"pending_validation": rows[0]["n"]}
    finally:
        await conn.close()

# ── main ────────────────────────────────────────────────────────────────
async def main():
    print("\n=== SovereignStackUnifiedOrchestrator — Single Cycle ===\n")

    domains = [
        ("migrations",              run_migration()),
        ("settlement_finalisation", run_settlement_finalisation()),
        ("reconciliation",          run_reconciliation()),
        ("ledger_truth",            run_ledger_truth()),
        ("uetr_backfill",           run_uetr_backfill()),
        ("isin_validation",         run_isin_validation()),
    ]

    results = await asyncio.gather(*[coro for _, coro in domains], return_exceptions=True)
    for (name, _), result in zip(domains, results):
        if isinstance(result, Exception):
            print(f"  {name:35s} ERROR: {result}")
        else:
            print(f"  {name:35s} OK: {result}")

    print("\n=== Cycle complete ===\n")

asyncio.run(main())
