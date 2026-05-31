import psycopg2
c = psycopg2.connect(host='korenetprog.postgres.database.azure.com', dbname='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
c.autocommit = True
cur = c.cursor()
# Check blocking queries
cur.execute("""
SELECT pid, now() - pg_stat_activity.query_start AS duration,
       query, state, wait_event_type, wait_event
FROM pg_stat_activity
WHERE (now() - pg_stat_activity.query_start) > interval '5 seconds'
  AND state != 'idle'
ORDER BY duration DESC
""")
rows = cur.fetchall()
print(f"Long-running queries: {len(rows)}")
for r in rows:
    print(f"  pid={r[0]} state={r[3]} wait={r[4]}/{r[5]} dur={r[1]} q={str(r[2])[:80]}")

# Check locks on transactions table
cur.execute("""
SELECT l.pid, l.mode, l.granted, a.state, a.query_start, left(a.query,80) as q
FROM pg_locks l
JOIN pg_stat_activity a ON a.pid = l.pid
WHERE l.relation = 'public.transactions'::regclass
""")
rows = cur.fetchall()
print(f"\nLocks on public.transactions: {len(rows)}")
for r in rows:
    print(f"  pid={r[0]} mode={r[1]} granted={r[2]} state={r[3]}")
c.close()
print("Done")
