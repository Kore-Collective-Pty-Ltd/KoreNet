import sys
sys.path.insert(0, "/app/Scripts/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
import _sql_env
cs = _sql_env.try_sql_connection_string("KORENET_SQL_CONNECTION_STRING")
conn = _sql_env.connect(cs, timeout=25)
conn.autocommit = True
cur = conn.dict_cursor()
cur.execute('SELECT "Id","VaultId","BankName","SwiftCode","AccountNumber","IsActive","IsNostroAccount","NostroAccountReference" FROM dbo."BankAccountPairings" WHERE "Id" LIKE %s OR "IsNostroAccount"=1 OR "AccountNumber"=%s OR "VaultId" LIKE %s', ("PAIR%","50023258486","%IVES%"))
rows = cur.fetchall()
for r in rows: print(dict(r))
print("---fabric.beneficiaries---")
try:
    cur.execute("SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s", ("fabric","beneficiaries"))
    print("ben cols:", [r["COLUMN_NAME"] for r in cur.fetchall()])
    cur.execute("SELECT * FROM fabric.beneficiaries WHERE account_number=%s", ("63193784006",))
    for r in cur.fetchall(): print(dict(r))
except Exception as e:
    print("ben query fail:", str(e)[:200])
conn.close()
