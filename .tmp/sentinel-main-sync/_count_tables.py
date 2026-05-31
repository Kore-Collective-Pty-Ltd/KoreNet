import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
cur = conn.cursor()

# Get record counts for key tables to assess data completeness
tables = [
    ("public","Transactions"),
    ("public","transactions"),
    ("ledger_finality","transactions"),
    ("public","ledger_entries"),
    ("public","settlement_transactions"),
    ("public","LedgerEntries"),
    ("sentinel","Transactions"),
    ("public","SentinelCases"),
]
print("Table record counts:")
for schema, tbl in tables:
    try:
        cur.execute(f'SELECT COUNT(*) FROM "{schema}"."{tbl}"')
        cnt = cur.fetchone()[0]
        print(f"  {schema}.{tbl}: {cnt:,}")
    except Exception as e:
        print(f"  {schema}.{tbl}: ERROR - {e}")
conn.close()
