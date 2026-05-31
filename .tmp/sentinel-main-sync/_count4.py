import psycopg2
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
conn.autocommit = True
cur = conn.cursor()
cur.execute("""
SELECT schemaname, relname, n_live_tup 
FROM pg_stat_user_tables 
WHERE n_live_tup > 0 
ORDER BY n_live_tup DESC 
LIMIT 25
""")
rows = cur.fetchall()
print("Non-empty tables (pg_stat live rows):")
for r in rows: print(f"  {r[0]}.{r[1]}: ~{r[2]:,}")
conn.close()
