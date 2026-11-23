import sys
sys.path.insert(0, "/app/Scripts/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
import _sql_env
cs = _sql_env.try_sql_connection_string("KORENET_SQL_CONNECTION_STRING")
conn = _sql_env.connect(cs, timeout=25)
conn.autocommit = True
cur = conn.dict_cursor()
cur.execute("SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME=%s", ("BankAccountPairings",))
print("cols:", [r["COLUMN_NAME"] for r in cur.fetchall()])
cur.execute('SELECT * FROM dbo."BankAccountPairings"')
for r in cur.fetchall():
    print(dict(r))
conn.close()
