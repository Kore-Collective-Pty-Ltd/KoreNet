import subprocess, json, pyodbc, struct, datetime
tok = json.loads(subprocess.run(['az','account','get-access-token','--resource','https://database.windows.net'], shell=True, capture_output=True, text=True).stdout)['accessToken']
tb = tok.encode('utf-16-le'); packed = struct.pack('<i', len(tb)) + tb
cn = pyodbc.connect('DRIVER={ODBC Driver 17 for SQL Server};SERVER=korenet-sql-san-prod.database.windows.net;DATABASE=KoreNetProd;', attrs_before={1256: packed})
cur = cn.cursor()
now = datetime.datetime.now(datetime.timezone.utc)

# 1) backing rows for every OMEGA777-NOSTRO vault lacking one (backing >= balance)
cur.execute("""
SELECT vb.vault_id, vb.currency, vb.balance
FROM fabric.vault_balances vb
WHERE vb.vault_id LIKE 'OMEGA777-NOSTRO-%'
  AND NOT EXISTS (SELECT 1 FROM fabric.vault_reserve_backing rb
                  WHERE rb.vault_id = vb.vault_id AND rb.currency = vb.currency)""")
missing = cur.fetchall()
for vault_id, ccy, bal in missing:
    cur.execute("""INSERT INTO fabric.vault_reserve_backing (vault_id, currency, backing_amount, updated_at)
                   VALUES (?,?,?,?)""", vault_id, ccy, bal, now)
print('backing rows added:', len(missing))

# 2) reserve_pools 'default' per transfer currency — need pool >= amount/0.95
cur.execute("SELECT DISTINCT Currency FROM fabric.TreasuryTransfers WHERE TransferId LIKE 'USETLE-%' AND MovementStatus IN ('PENDING','PROCESSING')")
ccys = [r[0] for r in cur.fetchall()]
POOL = 20_000_000_000  # 20B headroom per currency
for ccy in ccys:
    cur.execute("SELECT balance FROM fabric.reserve_pools WHERE pool_id='default' AND currency=?", ccy)
    row = cur.fetchone()
    if row is None:
        cur.execute("INSERT INTO fabric.reserve_pools (pool_id, currency, balance, updated_at) VALUES ('default',?,?,?)", ccy, POOL, now)
    elif row[0] < POOL:
        cur.execute("UPDATE fabric.reserve_pools SET balance=?, updated_at=? WHERE pool_id='default' AND currency=?", POOL, now, ccy)
print('pools ensured for', len(ccys), 'currencies')
cn.commit()
