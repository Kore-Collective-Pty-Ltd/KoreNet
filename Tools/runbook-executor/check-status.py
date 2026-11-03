import sys, os
for p in ["/app/Scripts/Scripts", "/app/Scripts", "/var/lib/runbook-executor/evidence/_pyfix"]:
    sys.path.insert(0, p)
from _sql_env import connect as sql_connect, try_sql_connection_string as opt
cs = opt("KORENET_SQL_CONNECTION_STRING") or opt("SQL_CONNECTION_STRING")
con = sql_connect(cs); cur = con.cursor()
try:
    print("balances", [[str(x)[:70] for x in r] for r in cur.execute("SELECT Id, Balance FROM dbo.Vaults WHERE Id IN ('INVESTEC-NOSTRO-50023258486','FNB-ZAR-VAULT-KORE-CHAIN-631937')").fetchall()])
except Exception as e:
    print("bal ERR", str(e)[:150])
try:
    cols = [r[0] for r in cur.execute("SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='fabric' AND TABLE_NAME='TreasuryTransfers' AND IS_NULLABLE='NO'").fetchall()]
    print("notnull_cols", cols)
except Exception as e:
    print("cols ERR", str(e)[:150])
