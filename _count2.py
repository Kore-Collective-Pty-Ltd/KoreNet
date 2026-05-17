import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
cur = conn.cursor()

# Check all ledger_finality tables for data
cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='ledger_finality' ORDER BY 1")
lf_tables = [r[0] for r in cur.fetchall()]
print("ledger_finality table counts:")
for tbl in lf_tables:
    try:
        cur.execute(f'SELECT COUNT(*) FROM ledger_finality."{tbl}"')
        cnt = cur.fetchone()[0]
        if cnt > 0:
            print(f"  {tbl}: {cnt:,}")
    except: pass

# SentinelCases / SentinelTimers (PascalCase)
for schema_tbl in [("public","SentinelCases"),("public","SentinelTimers"),("public","SentinelEscalations")]:
    s,t = schema_tbl
    try:
        cur.execute(f'SELECT COUNT(*) FROM "{s}"."{t}"')
        print(f"  {s}.{t}: {cur.fetchone()[0]:,}")
    except: pass

# settlement schema
cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='settlement' AND table_type='BASE TABLE' ORDER BY 1")
for r in cur.fetchall():
    try:
        cur.execute(f'SELECT COUNT(*) FROM settlement."{r[0]}"')
        cnt = cur.fetchone()[0]
        if cnt > 0:
            print(f"  settlement.{r[0]}: {cnt:,}")
    except: pass
conn.close()
