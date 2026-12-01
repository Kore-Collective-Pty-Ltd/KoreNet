import sys
sys.path.insert(0, "/app/Scripts/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
import _sql_env
cs = _sql_env.try_sql_connection_string("KORENET_SQL_CONNECTION_STRING")
conn = _sql_env.connect(cs, timeout=25)
conn.autocommit = True
cur = conn.dict_cursor()
cur.execute("SELECT uetr, finality_state, expected_gross_amount, currency, created_at FROM railsync.canonical_payment WHERE uetr=%s OR correlation_id=%s", ("2d46faac-33fc-40b8-a854-8f293b8f65e3","2d46faac-33fc-40b8-a854-8f293b8f65e3"))
rows = cur.fetchall()
print("rows for claimed uetr/correlation:", rows)
cur.execute("SELECT TOP 5 uetr, finality_state, expected_gross_amount, currency, created_at FROM railsync.canonical_payment WHERE expected_gross_amount=5000.00 AND currency=%s ORDER BY created_at DESC", ("ZAR",))
for r in cur.fetchall():
    print("recent 5000:", r)
conn.close()
