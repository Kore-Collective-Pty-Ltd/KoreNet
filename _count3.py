import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
conn.autocommit = True
cur = conn.cursor()

# Check settlement schema tables
for tbl in ['payment','payment_state_transition','post_settlement_escalation','post_settlement_trigger','settlement_confirmation']:
    try:
        cur.execute(f'SELECT COUNT(*) FROM settlement."{tbl}"')
        cnt = cur.fetchone()[0]
        if cnt > 0: print(f"  settlement.{tbl}: {cnt:,}")
        else: print(f"  settlement.{tbl}: 0")
    except Exception as e:
        print(f"  settlement.{tbl}: ERROR {e}")

# Check non-zero public tables
cur.execute("""
SELECT schemaname, tablename, n_live_tup 
FROM pg_stat_user_tables 
WHERE n_live_tup > 0 
ORDER BY n_live_tup DESC 
LIMIT 20
""")
rows = cur.fetchall()
print("\nNon-empty tables (by live row count):")
for r in rows: print(f"  {r[0]}.{r[1]}: ~{r[2]:,}")
conn.close()
