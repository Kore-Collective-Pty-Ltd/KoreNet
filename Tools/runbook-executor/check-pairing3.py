import sys
sys.path.insert(0, "/app/Scripts/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
import _sql_env
cs = _sql_env.try_sql_connection_string("KORENET_SQL_CONNECTION_STRING")
conn = _sql_env.connect(cs, timeout=25)
conn.autocommit = True
cur = conn.dict_cursor()
cur.execute('SELECT "Id","VaultId","SwiftCode","AccountNumber","IsActive","IsNostroAccount","NostroAccountReference" FROM dbo."BankAccountPairings" WHERE "VaultId" LIKE %s OR "Id" LIKE %s OR "Id"=%s', ("%OMEGA%","%OMG%","PAIR-OMG777-SB-NOSTRO-001"))
for r in cur.fetchall(): print(dict(r))
conn.close()
