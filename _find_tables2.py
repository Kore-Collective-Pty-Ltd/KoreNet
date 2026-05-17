import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
cur = conn.cursor()

for schema_table in [
    ('public','transactions'),
    ('payments_sa','transactions'),
    ('sentinel','Transactions'),
    ('ledger_finality','transactions'),
    ('settlement','payment'),
]:
    schema, tbl = schema_table
    cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name=%s ORDER BY ordinal_position", (schema, tbl))
    cols = [r[0] for r in cur.fetchall()]
    print(f'{schema}.{tbl}: {cols[:8]}{"..." if len(cols)>8 else ""}')

conn.close()
