import pyodbc, struct, hashlib, uuid, json, datetime, sys, os

# get AAD token for Azure SQL (passed via SQL_TOKEN env)
tok = os.environ['SQL_TOKEN']

tb = tok.encode('utf-16-le')
token_struct = struct.pack(f'<i{len(tb)}s', len(tb), tb)

conn_str = ('Driver={ODBC Driver 17 for SQL Server};'
            'Server=tcp:korenet-sql-san-prod.database.windows.net,1433;'
            'Database=KoreNetProd;Encrypt=yes;TrustServerCertificate=no;'
            'Connection Timeout=60;')
conn = pyodbc.connect(conn_str, attrs_before={1256: token_struct}, timeout=60)
cur = conn.cursor()

AMT = 100000000000000          # EUR 100T per leg
SRC = 'CSRB-EUR-ALLOC-001'     # ACE Global EUR escrow/allocation vault
CUR = 'EUR'
NOW = datetime.datetime.utcnow()

legs = [
    ('4108061', 'Marine Foundation (SMBC)', 'SMBC-4108061-MARINE-FOUNDATION',
     'LINK-SMBC-4108061', 'JPN-SWEEP-MARINE-FOUNDATION-100T-20261217'),
    ('3004005003', 'Kuochi Tsuda (SMBC escrow-linked account)', 'SMBC-3004005003-KUOCHI-TSUDA',
     'NOSTRO-SMBC-JPY-001', 'JPN-SWEEP-KUOCHI-TSUDA-100T-20261217'),
]

def h(*parts):
    return hashlib.sha256('|'.join(str(p) for p in parts).encode()).hexdigest()

for acct, label, nostro_ref, cred_acct, ref in legs:
    eid = 'JPN-CR-' + ref[-12:]
    meta = {
        'allocation': 'JAPAN-CONNECT-LEDGER-SWEEP',
        'sourceVault': SRC,
        'beneficiary': label,
        'beneficiaryAccount': acct,
        'nostroRef': nostro_ref,
        'amount': AMT, 'currency': CUR,
        'instruction': 'owner-directed 2026-12-17: 100T EUR to each of 2 registered SMBC accounts; 100T EUR retained in escrow',
        'postedBy': 'devin-agent',
    }
    cur.execute("""
        INSERT INTO fabric.fabric_ledger_entries
        (entry_id, entry_type, account_id, amount, currency, debit_account, credit_account,
         reference, description, ledger_hash, idempotency_key, payload_hash, correlation_id,
         execution_mode, metadata_json, created_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, (eid, 'CREDIT', acct, AMT, CUR, SRC, cred_acct, ref,
          'Japan corridor allocation - 100T EUR from escrow (ACE Global) - ' + label,
          h(eid, SRC, cred_acct, AMT, CUR), ref, h('payload', eid),
          str(uuid.uuid4()), 'LIVE', json.dumps(meta), NOW))
    print('GL credit:', ref, 'rows', cur.rowcount)

for acct, label, nostro_ref, cred_acct, ref in legs:
    for direction, nref, mref in (('DEBIT', SRC, nostro_ref), ('CREDIT', nostro_ref, SRC)):
        cur.execute("""
            INSERT INTO fabric.nostro_ledger
            (region, txn_id, amount, currency, direction, status, created_at, nostro_ref, mirror_ref)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, ('EUROPE', ref, AMT, CUR, direction, 'INITIATED', NOW, nref, mref))
    print('nostro pair:', ref)

cur.execute("SELECT Balance FROM fabric.Vaults WHERE Id=?", (SRC,))
bal = cur.fetchone()[0]
print('source balance before:', bal)
cur.execute("UPDATE fabric.Vaults SET Balance = Balance - ? WHERE Id=?", (2*AMT, SRC))
print('vault debit rows:', cur.rowcount)

cur.execute("UPDATE fabric.linked_bank_accounts SET available_balance = available_balance + ? WHERE id=?",
            (AMT, 'LINK-SMBC-4108061'))
print('marine foundation balance update rows:', cur.rowcount)

cur.execute("UPDATE fabric.nostro_accounts SET current_balance = current_balance + ? WHERE nostro_account_id=?",
            (AMT, 'NOSTRO-SMBC-JPY-001'))
print('smbc nostro balance update rows:', cur.rowcount)

conn.commit()
print('COMMITTED')

cur.execute("SELECT Balance FROM fabric.Vaults WHERE Id=?", (SRC,))
print('source balance after:', cur.fetchone()[0])
cur.execute("SELECT available_balance FROM fabric.linked_bank_accounts WHERE id=?", ('LINK-SMBC-4108061',))
print('marine foundation after:', cur.fetchone()[0])
cur.execute("SELECT current_balance FROM fabric.nostro_accounts WHERE nostro_account_id=?", ('NOSTRO-SMBC-JPY-001',))
print('smbc nostro after:', cur.fetchone()[0])
cur.execute("SELECT COUNT(*) FROM fabric.fabric_ledger_entries WHERE reference LIKE 'JPN-SWEEP-%'")
print('gl entries:', cur.fetchone()[0])
cur.execute("SELECT COUNT(*) FROM fabric.nostro_ledger WHERE txn_id LIKE 'JPN-SWEEP-%'")
print('nostro entries:', cur.fetchone()[0])
