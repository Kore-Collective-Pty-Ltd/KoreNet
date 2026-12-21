import importlib.util, uuid, json
spec=importlib.util.spec_from_file_location('h','/app/Scripts/rb_sbukoacres_sbicszmx_vault_funding_001.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
conn=m.sql_conn(); cur=conn.cursor()
cur.execute("SELECT COUNT(*) FROM fabric.TreasuryRecipients WHERE RecipientCode='SBICSZMX-TENANT-ACC-9110006589602'")
print('recipient exists:',cur.fetchone())
tid='USETLE-KVMASTER-SBICSZMX-SBUKOACRES-ZAR550M-001'
details=json.dumps({'Provider':'UNIVERSAL_SETTLEMENT','Method':'UNIVERSAL_SETTLEMENT','Details':{'bic':'SBICSZMX','bankBic':'SBICSZMX','beneficiaryName':'SBUKOACRES PTY LTD','beneficiaryAccount':'9110006589602','creditorBank':'standard-bank-eswatini','branch':'663164'}})
meta=json.dumps({'ownerInstruction':'usettle treasury vault to account 550m','runbookId':'RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001','canonicalPayment':'058AD64C-F342-4A64-9B26-56D4FAFCBE1A','canonicalUetr':'f9900081-9568-4dd9-aa84-c00eeb6572c3','source':'agent-direct-instruction','correlationId':'USETLE-SBUKOACRES-550M-20261220'})
cur.execute("""INSERT INTO fabric.TreasuryTransfers
(TransferId,FromVaultId,ToRecipientCode,ReservationId,Amount,Currency,TransferType,Status,Provider,Method,DestinationDetails,Metadata,ProviderReference,ErrorMessage,WebhookUrl,CreatedAt,CompletedAt,InitiatedBy,Uetr,FailedAt,LastError,AttemptCount,ProcessingLeaseUntil,MovementStatus)
VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
 tid,'KV-MASTER-ZAR-TREASURY','SBICSZMX-TENANT-ACC-9110006589602',None,550000000.00,'ZAR','BANK_TRANSFER','PENDING','UNIVERSAL_SETTLEMENT','UNIVERSAL_SETTLEMENT',
 details,meta,None,None,None,'2026-12-20 12:00:00',None,'bryan@korenet.cloud','f9900081-9568-4dd9-aa84-c00eeb6572c3',None,None,0,None,None)
conn.commit(); print('transfer inserted', tid)
cur.execute('SELECT TransferId,Status,MovementStatus,AttemptCount FROM fabric.TreasuryTransfers WHERE TransferId=?',(tid,))
print(cur.fetchone())
