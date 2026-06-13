import psycopg2, json
conn = psycopg2.connect(host='korenetprog.postgres.database.azure.com', database='korenet_fabric', user='bryanadmin', password='S!exy!@#12345', sslmode='require')
cur = conn.cursor()
cur.execute("SELECT c.relname, c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='settlement'")
objs = {r[0]: r[1] for r in cur.fetchall()}
# Also check columns of payment_status_view
if 'payment_status_view' in objs:
    cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='settlement' AND table_name='payment_status_view' ORDER BY ordinal_position")
    cols = [r[0] for r in cur.fetchall()]
else:
    cols = []
conn.close()
print(json.dumps({"objects": objs, "payment_status_view_cols": cols}))
