import subprocess, json, pyodbc, struct
tok = json.loads(subprocess.run(['az','account','get-access-token','--resource','https://database.windows.net'], shell=True, capture_output=True, text=True).stdout)['accessToken']
tb = tok.encode('utf-16-le'); packed = struct.pack('<i', len(tb)) + tb
cn = pyodbc.connect('DRIVER={ODBC Driver 17 for SQL Server};SERVER=korenet-sql-san-prod.database.windows.net;DATABASE=KoreNetProd;', attrs_before={1256: packed}, timeout=30)
cn.autocommit = True
cur = cn.cursor()
cur.execute("""
IF NOT EXISTS (SELECT 1 FROM sys.indexes i JOIN sys.tables t ON i.object_id=t.object_id
    JOIN sys.schemas s ON t.schema_id=s.schema_id
    WHERE s.name='finality' AND t.name='sentinel_alert' AND i.name='IX_sentinel_alert_escalation_lookup')
CREATE NONCLUSTERED INDEX [IX_sentinel_alert_escalation_lookup]
ON [finality].[sentinel_alert] ([kore_id], [sentinel_type], [alert_type], [status], [escalation_level])
INCLUDE ([escalated_at])
WITH (ONLINE = ON, FILLFACTOR = 90);""")
print('index created')
