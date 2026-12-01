import sys
sys.path.insert(0, "/app/Scripts/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
import _sql_env
cs = _sql_env.try_sql_connection_string("KORENET_SQL_CONNECTION_STRING")
conn = _sql_env.connect(cs, timeout=25)
conn.autocommit = True
cur = conn.dict_cursor()
try:
    cur.execute("SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s", ("fabric","beneficiaries"))
    print("fabric.beneficiaries cols:", [r["COLUMN_NAME"] for r in cur.fetchall()])
except Exception as e:
    print("cols fail:", str(e)[:150])
try:
    cur.execute("SELECT * FROM fabric.beneficiaries WHERE account_number=%s AND swift_code=%s", ("63193784006","FIRNZAJJ"))
    print("fabric.beneficiaries hit:", cur.fetchall())
except Exception as e:
    print("ben fail:", str(e)[:200])
try:
    cur.execute("SELECT * FROM dbo.linked_bank_accounts WHERE account_number=%s AND swift_code=%s", ("63193784006","FIRNZAJJ"))
    print("linked_bank_accounts hit:", cur.fetchall())
except Exception as e:
    print("lba fail:", str(e)[:200])
conn.close()
