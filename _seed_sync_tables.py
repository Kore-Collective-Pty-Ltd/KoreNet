# ---------------------------------------------------------------------------
# W18-KWARG-CLAIMS -- explicit caller kwargs / literal claims asserting
# payment outcomes relabelled to honest floors (UNCONFIRMED_NOT_EVIDENCED /
# NOT_EVIDENCED / NOT_POSTED / UNVERIFIED / LEDGER_ACCEPTED / PDNG /
# PROCESSING / PENDING). truthNote: kwargs are inputs, not defaults;
# asserted outcomes carried no rail/ledger/bank evidence behind them.
# See docs/omega-master-directive/fleet/W18-KWARG-CLAIMS.md
# ---------------------------------------------------------------------------
import psycopg2

conn = psycopg2.connect(
    host="korenetprog.postgres.database.azure.com",
    database="korenet_fabric",
    user="bryanadmin",
    password="S!exy1!@#12345",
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
CREATE TABLE IF NOT EXISTS ledger_sync_status (
    id SERIAL PRIMARY KEY, service_name TEXT NOT NULL,
    drift_score NUMERIC(10,6) NOT NULL DEFAULT 0,
    unreconciled_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
""")
print('Tables ensured')

for svc in SERVICES:
    cur.execute("INSERT INTO uetr_sync_ledger (service_name, uetr, sync_status) VALUES (%s, %s, 'UNVERIFIED')", (svc, f'BOOT-{svc}'))
    cur.execute("INSERT INTO uv_sync_ledger (service_name, current_state) VALUES (%s, 'UNVERIFIED')", (svc,))
    for rail in RAILS:
        cur.execute("INSERT INTO rail_sync_ledger (service_name, rail_name, is_synced) VALUES (%s, %s, FALSE)", (svc, rail))
    cur.execute("INSERT INTO ledger_sync_status (service_name, drift_score, unreconciled_count) VALUES (%s, 0, 0)", (svc,))

cur.close()
conn.close()
print(f'Seeded {len(SERVICES)} services x 4 tables')
