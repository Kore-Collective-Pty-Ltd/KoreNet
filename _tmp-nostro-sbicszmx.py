import importlib.util, json
spec=importlib.util.spec_from_file_location('h','/app/Scripts/rb_sbukoacres_sbicszmx_vault_funding_001.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
conn=m.sql_conn(); cur=conn.cursor()
NID='NOSTRO-SBICSZMX-ZAR-001'
# 1) fabric.nostro_accounts (idempotent)
cur.execute("SELECT COUNT(*) FROM fabric.nostro_accounts WHERE nostro_account_id=?", (NID,))
if cur.fetchone()[0]==0:
    cur.execute("""INSERT INTO fabric.nostro_accounts
    (nostro_account_id,vault_id,bank_name,swift_code,account_number,currency,jurisdiction,
     current_balance,minimum_balance,maximum_balance,status,is_active,is_reconciled,
     enable_auto_reconciliation,enable_real_time_settlement,created_at,updated_at,created_by,account_role)
    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
    NID,'KORE-VLT-4242141C-8008','Standard Bank Eswatini','SBICSZMX','9110006589602','ZAR','SZ',
    0,0,0,'ACTIVE',1,0,1,1,'2026-12-20 13:10:00','2026-12-20 13:10:00','bryan@korenet.cloud','TREASURY_NOSTRO')
    print('fabric.nostro_accounts inserted')
else:
    print('fabric.nostro_accounts exists')
# 2) mirror into reconciliation.NostroAccounts
cur.execute("SELECT COUNT(*) FROM reconciliation.NostroAccounts WHERE NostroAccountId=?", (NID,))
if cur.fetchone()[0]==0:
    cur.execute("""INSERT INTO reconciliation.NostroAccounts
    (NostroAccountId,InstitutionId,AccountId,Currency,MaterialityThreshold,OpeningBalance,IntradayBalance,AvailableBalance,ReservedBalance,ClosingBalance,LastReconciledAtUtc,BreakCount)
    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
    NID,'SBICSZMX','9110006589602','ZAR',0.01,0,0,0,0,0,None,0)
    print('reconciliation.NostroAccounts mirror inserted')
else:
    print('reconciliation mirror exists')
conn.commit()
cur.execute("SELECT nostro_account_id,vault_id,bank_name,swift_code,account_number,currency,status,account_role FROM fabric.nostro_accounts WHERE nostro_account_id=?",(NID,))
print(dict(zip([d[0] for d in cur.description],[str(x) for x in cur.fetchone()])))
cur.execute("SELECT NostroAccountId,InstitutionId,AccountId,Currency,AvailableBalance FROM reconciliation.NostroAccounts WHERE NostroAccountId=?",(NID,))
print(dict(zip([d[0] for d in cur.description],[str(x) for x in cur.fetchone()])))
