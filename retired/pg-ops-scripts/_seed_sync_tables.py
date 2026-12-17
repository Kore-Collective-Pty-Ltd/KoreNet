# ---------------------------------------------------------------------------
# W18-KWARG-CLAIMS -- explicit caller kwargs / literal claims asserting
# payment outcomes relabelled to honest floors (UNCONFIRMED_NOT_EVIDENCED /
# NOT_EVIDENCED / NOT_POSTED / UNVERIFIED / LEDGER_ACCEPTED / PDNG /
# PROCESSING / PENDING). truthNote: kwargs are inputs, not defaults;
# asserted outcomes carried no rail/ledger/bank evidence behind them.
# See docs/omega-master-directive/fleet/W18-KWARG-CLAIMS.md
# ---------------------------------------------------------------------------
import os

import psycopg2

# W24 credential hygiene: hardcoded PostgreSQL password removed. Credentials
# must come from the environment / Key Vault — never inline. Fail closed
# when unset. (Credential ROTATION + git-history scrub remain owner actions —
# the leaked value is still in history.)
_PG_PASSWORD = os.environ.get("KORENET_PG_PASSWORD")
if not _PG_PASSWORD:
    raise RuntimeError(
        "KORENET_PG_PASSWORD env var is required — no hardcoded password "
        "fallback permitted (W24)."
    )
_PG_USER = os.environ.get("KORENET_PG_USER") or os.environ.get("KORENET_DB_USER")
if not _PG_USER:
    raise RuntimeError(
        "KORENET_PG_USER (or KORENET_DB_USER) env var is required — "
        "no hardcoded user fallback permitted (W26)."
    )

conn = psycopg2.connect(
    host=os.environ.get("KORENET_PG_HOST", "korenetprog.postgres.database.azure.com"),
    database=os.environ.get("KORENET_PG_DATABASE", "korenet_fabric"),
    user=_PG_USER,
    password=_PG_PASSWORD,
    sslmode="require",
)

SERVICES = [
    'KoreOracle','KorePulse','KoreValues','KoreID','KoreRouter','KoreNow','KoreOrchestrator',
    'KorePay','KoreVault','KoreBridge','KoreCard','KoreExchange','KoreSettlement','KoreLedger',
    'KoreMesh','Sentinel','Watchdog','KoreISO','Treasury','KORS','KoreNation','KoreTunnel',
    'KoreGlobal','KoreAudit','KoreQuantum','KoreSafe','GlobalMesh','LICK','PaymentReconciliation',
    'PaymentFinality','RailSync','KorePassport','KoreGuard','Escrow','ULL','KoreSwiftNet',
    'SmartContracts','Stablecoin','OmniView','KoreOrch','FX','OnOffRamp','GSSC','PayBlockX',
    'PayLocksX','Sahara','KorePayX','KoreTradeX','KoreDex','KoreNext','KoreTreasury','KoreOps',
    'KoreChain','GBCC','SatelliteMesh','KoreReconcile','KoreRecognition','KESF','engines_router'
]
RAILS = ['SWIFT','SEPA','FEDWIRE','ACH','RTGS','SADC','CHAPS','TARGETS2']

conn.autocommit = True
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS uetr_sync_ledger (
    id SERIAL PRIMARY KEY, service_name TEXT NOT NULL,
    uetr TEXT, sync_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS uv_sync_ledger (
    id SERIAL PRIMARY KEY, service_name TEXT NOT NULL,
    current_state TEXT NOT NULL DEFAULT 'PENDING',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS rail_sync_ledger (
    id SERIAL PRIMARY KEY, service_name TEXT NOT NULL,
    rail_name TEXT NOT NULL, is_synced BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
# ---------------------------------------------------------------------------
# W19-MICRO truthNote: ledger_sync_status.drift_score / unreconciled_count
# were seeded as literal 0/0 — asserting "zero drift, fully reconciled" for
# every service with no measurement ever taken. NULL now means "never
# measured" (fail-closed); consumers must treat NULL as not-synced.
# Columns are made nullable (ALTER for pre-existing tables) and the seed
# writes NULL. Prior fabricated 0/0 rows for the seeded services are
# corrected to NULL — no drift-measurement writer exists for this table.
# ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ledger_sync_status (
    id SERIAL PRIMARY KEY, service_name TEXT NOT NULL,
    drift_score NUMERIC(10,6),
    unreconciled_count INTEGER,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE ledger_sync_status ALTER COLUMN drift_score DROP NOT NULL;
ALTER TABLE ledger_sync_status ALTER COLUMN unreconciled_count DROP NOT NULL;
""")
print('Tables ensured')

for svc in SERVICES:
    cur.execute("INSERT INTO uetr_sync_ledger (service_name, uetr, sync_status) VALUES (%s, %s, 'UNVERIFIED')", (svc, f'BOOT-{svc}'))
    cur.execute("INSERT INTO uv_sync_ledger (service_name, current_state) VALUES (%s, 'UNVERIFIED')", (svc,))
    for rail in RAILS:
        cur.execute("INSERT INTO rail_sync_ledger (service_name, rail_name, is_synced) VALUES (%s, %s, FALSE)", (svc, rail))
    # W19-MICRO: NULL = never measured (was fabricated 0/0 = "perfectly
    # reconciled"). drift_score/unreconciled_count have no measurement
    # writer — honest absence, not a fake clean bill.
    cur.execute("INSERT INTO ledger_sync_status (service_name, drift_score, unreconciled_count) VALUES (%s, NULL, NULL)", (svc,))

# Correct previously seeded fabricated 0/0 rows for these services.
cur.execute(
    "UPDATE ledger_sync_status SET drift_score = NULL, unreconciled_count = NULL "
    "WHERE service_name = ANY(%s) AND drift_score = 0 AND unreconciled_count = 0",
    (SERVICES,),
)

cur.close()
conn.close()
print(f'Seeded {len(SERVICES)} services x 4 tables')
