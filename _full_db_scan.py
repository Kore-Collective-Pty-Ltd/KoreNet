import asyncio, asyncpg, os

# W26 credential scrub: no hardcoded DSN/password. Fail closed when unset.
BASE = os.environ.get("KORENET_PG_BASE_URL")
if not BASE:
    raise RuntimeError(
        "KORENET_PG_BASE_URL env var is required (postgres base DSN ending in '/') — "
        "no hardcoded DSN fallback permitted (W26)."
    )

DATABASES = [
    "postgres", "korenet", "korenet_accounts", "korenet_accounts_orchestrator",
    "korenet_api", "korenet_approvals", "korenet_arming", "korenet_bankserv",
    "korenet_card_orchestrator", "korenet_cards", "korenet_cases", "korenet_channel",
    "korenet_clearing", "korenet_compliance", "korenet_credit_recon",
    "korenet_credit_reconciliation", "korenet_crm", "korenet_fabric",
    "korenet_finality", "korenet_glcontrol", "korenet_gssc", "korenet_ledger",
    "korenet_ledger_finality", "korenet_mlg_anomaly", "korenet_onboarding",
    "korenet_payment_finality", "korenet_payments", "korenet_reconcile",
    "korenet_sentinel", "korenet_sentinel_escalation", "korenet_sentinel_inbound",
    "korenet_sentinel_worker", "korenet_sovereign", "korenet_treasury",
    "korenet_visibility", "korenet_watchdog", "koreops", "ledger_finality",
    "mlg_anomaly_hunt", "blockscout",
]

async def scan_db(db):
    results = []
    try:
        pool = await asyncpg.create_pool(dsn=BASE+db, ssl="require", min_size=1, max_size=1, command_timeout=8)
        async with pool.acquire() as c:
            tables = await c.fetch(
                "SELECT table_schema, table_name FROM information_schema.tables "
                "WHERE table_type='BASE TABLE' AND table_schema NOT IN ('information_schema','pg_catalog') "
                "ORDER BY table_schema, table_name"
            )
            for row in tables:
                schema = row["table_schema"]
                tbl = row["table_name"]
                try:
                    cnt = await c.fetchval(f'SELECT COUNT(*) FROM "{schema}"."{tbl}"')
                    if cnt and cnt > 0:
                        results.append((db, schema, tbl, cnt))
                except Exception:
                    pass
        await pool.close()
    except Exception as e:
        pass
    return results

async def main():
    all_data = []
    for db in DATABASES:
        rows = await scan_db(db)
        for r in rows:
            print(f"[DATA] {r[0]}.{r[1]}.{r[2]}: {r[3]} rows")
            all_data.append(r)
    if not all_data:
        print("No non-empty tables found across all databases.")
    else:
        print(f"\nTotal: {len(all_data)} non-empty tables across {len(DATABASES)} databases")

asyncio.run(main())
