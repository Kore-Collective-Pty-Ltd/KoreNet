import psycopg2, json, os, sys
conn = psycopg2.connect(
    host='korenetprog.postgres.database.azure.com',
    database='korenet_fabric',
    user='bryanadmin',
    password='S!exy!@#12345',
    sslmode='require'
)
cur = conn.cursor()
cols = [
    ('settlement_status', "TEXT NOT NULL DEFAULT 'PENDING'"),
    ('ledger_truth', "TEXT NOT NULL DEFAULT 'UNVERIFIED'"),
    ('finality_at', 'TIMESTAMPTZ'),
    ('reconciled_at', 'TIMESTAMPTZ'),
    ('reconciliation_ref', 'TEXT'),
    ('ledger_hash', 'TEXT'),
    ('settlement_cycle', 'TEXT'),
]
applied = []
skipped = []
for col, defn in cols:
    cur.execute(
        'SELECT EXISTS(SELECT 1 FROM information_schema.columns '
        'WHERE table_name=%s AND column_name=%s)',
        ('transaction_legs', col)
    )
    exists = cur.fetchone()[0]
    if not exists:
        cur.execute('ALTER TABLE transaction_legs ADD COLUMN ' + col + ' ' + defn)
        applied.append(col)
    else:
        skipped.append(col)

backfill_sql = (
    "UPDATE transaction_legs SET settlement_status = CASE "
    "WHEN current_state IN ('SETTLED','FINALIZED','COMPLETED') THEN 'SETTLED' "
    "WHEN current_state IN ('FAILED','REJECTED','CANCELLED') THEN 'REJECTED' "
    "WHEN current_state IN ('PROCESSING','CLEARING') THEN 'IN_PROGRESS' "
    "ELSE 'PENDING' END WHERE settlement_status = 'PENDING'"
)
cur.execute(backfill_sql)

ledger_sql = (
    "UPDATE transaction_legs SET ledger_truth = CASE "
    "WHEN settlement_status = 'SETTLED' THEN 'PENDING_HASH' "
    "ELSE 'UNVERIFIED' END "
    "WHERE ledger_truth = 'UNVERIFIED' OR ledger_truth IS NULL"
)
cur.execute(ledger_sql)

conn.commit()
conn.close()
print(json.dumps({'status': 'OK', 'applied': applied, 'skipped': skipped}))
