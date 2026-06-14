import psycopg2, json

DATABASES = [
    ('postgres',              'S!exy!@#12345'),
    ('korenet_fabric',        'S!exy!@#12345'),
    ('korenet_ledger_finality','S!exy!@#12345'),
]

NEW_COLS = [
    ('settlement_status',  "TEXT NOT NULL DEFAULT 'PENDING'"),
    ('ledger_truth',       "TEXT NOT NULL DEFAULT 'UNVERIFIED'"),
    ('finality_at',        'TIMESTAMPTZ'),
    ('reconciled_at',      'TIMESTAMPTZ'),
    ('reconciliation_ref', 'TEXT'),
    ('ledger_hash',        'TEXT'),
    ('settlement_cycle',   'TEXT'),
]

report = {}
for db, pw in DATABASES:
    try:
        conn = psycopg2.connect(
            host='korenetprog.postgres.database.azure.com',
            database=db, user='bryanadmin', password=pw, sslmode='require'
        )
        cur = conn.cursor()
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name='transaction_legs' ORDER BY ordinal_position")
        existing = [r[0] for r in cur.fetchall()]
        if not existing:
            report[db] = 'no transaction_legs table'
            conn.close()
            continue
        applied = []
        for col, defn in NEW_COLS:
            if col not in existing:
                cur.execute('ALTER TABLE transaction_legs ADD COLUMN ' + col + ' ' + defn)
                applied.append(col)
        if applied:
            conn.commit()
        conn.close()
        report[db] = {'existing': existing, 'applied': applied}
    except Exception as e:
        report[db] = 'ERROR: ' + str(e)

print(json.dumps(report, indent=2))
