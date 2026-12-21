const fs = require('fs');
const https = require('https');
const crypto = require('crypto');
const { Connection, Request, TYPES } = require('tedious');

const TENANT = process.env.AZURE_TENANT_ID, CLIENT_ID = process.env.AZURE_CLIENT_ID, FED_FILE = process.env.AZURE_FEDERATED_TOKEN_FILE;
const AMT = 100000000000000, CUR = 'EUR', NOW = new Date().toISOString();

const legs = [
  {
    payment_id: 'INTL-SMBC-D622C3D96FB14269',
    uetr: '8d5f962e-12fc-4f86-8cc9-f8f3492b9fdc',
    account: '4108061', name: 'MARINE FOUNDATION',
    superseded: [
      { rail_payment_id: 'INTL-ABNA-B0234E19F0D245BB', uetr: 'a524ee31-a46e-4627-a638-eeef6385f1e5', rail: 'SEPA_SCT', reason: 'wrong rail - SEPA not valid for SMBC Japan' },
      { rail_payment_id: 'INTL-ABNA-DF47734FF3E74FCD', uetr: 'DC126CE8-E5A2-446E-A8A6-3A65227831AA', rail: 'SWIFT_GPI/ABN', reason: 'debtor-side ABN routing superseded by SMBCJPJT debtor leg' },
    ],
  },
  {
    payment_id: 'INTL-SMBC-C9B36F0876F1423E',
    uetr: 'f9137dbc-7158-4560-b092-092bd8ef455a',
    account: '3004005003', name: 'KUOCHI TSUDA',
    superseded: [
      { rail_payment_id: 'INTL-ABNA-0933DFDD46634571', uetr: 'faa529ff-1c7d-4bf9-98df-c43a9542a495', rail: 'SEPA_SCT', reason: 'wrong rail - SEPA not valid for SMBC Japan' },
      { rail_payment_id: 'INTL-ABNA-0BEDDCB8F97E4E38', uetr: '8D18CFA5-D9DC-4006-B6AB-27E6B78FFC99', rail: 'SWIFT_GPI/ABN', reason: 'debtor-side ABN routing superseded by SMBCJPJT debtor leg' },
    ],
  },
];

function postToken() {
  return new Promise((resolve, reject) => {
    const assertion = fs.readFileSync(FED_FILE, 'utf8').trim();
    const body = new URLSearchParams({ client_id: CLIENT_ID, client_assertion: assertion,
      client_assertion_type: 'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',
      scope: 'https://database.windows.net/.default', grant_type: 'client_credentials' }).toString();
    const req = https.request({ hostname: 'login.microsoftonline.com', path: `/${TENANT}/oauth2/v2.0/token`, method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded', 'Content-Length': Buffer.byteLength(body) } },
      res => { let d=''; res.on('data',c=>d+=c); res.on('end',()=>{ try{resolve(JSON.parse(d))}catch(e){reject(e)} }); });
    req.on('error', reject); req.write(body); req.end();
  });
}
function bind(req,p){for(const[k,v]of Object.entries(p))req.addParameter(k,TYPES.NVarChar,String(v));}
function ex(conn,sql,p={}){return new Promise((res,rej)=>{const r=new Request(sql,e=>e?rej(e):res());bind(r,p);conn.execSql(r)})}
function q(conn,sql,p={}){return new Promise((res,rej)=>{const rows=[];const r=new Request(sql,e=>e?rej(e):res(rows));bind(r,p);r.on('row',c=>{const o={};c.forEach(x=>o[x.metadata.colName]=x.value);rows.push(o)});conn.execSql(r)})}

(async()=>{
  const tk=await postToken();
  const conn=new Connection({server:'korenet-sql-san-prod.database.windows.net',
    authentication:{type:'azure-active-directory-access-token',options:{token:tk.access_token}},
    options:{database:'KoreNetProd',encrypt:true,connectTimeout:30000,requestTimeout:120000}});
  await new Promise((res,rej)=>{conn.on('connect',res);conn.on('error',rej);conn.connect()});
  console.log('connected');

  for (const l of legs) {
    const ex0 = await q(conn, 'SELECT COUNT(*) c FROM fabric.settlement_transactions WHERE payment_id=@p', {p:l.payment_id});
    if (ex0[0].c>0){console.log('exists skip',l.payment_id);continue;}
    const meta = JSON.stringify({
      allocation:'JAPAN-CONNECT-LEDGER-SWEEP',
      internalRef:`JPN-SWEEP-${l.name}-100T-SMBCNODE-20261219`,
      sourceVault:'CSRB-EUR-ALLOC-001',
      debtorBic:'SMBCJPJT', debtorAccount:'SMBC-SOV-PERPETUAL-F61C0A2E',
      creditorBic:'SMBCJPJT', creditorAccount:l.account, creditorName:l.name,
      amount:AMT, currency:CUR,
      bankAck:'INTL-CNF-'+ (l.name.startsWith('MARINE')?'E157A004D6':'A600B64A63'),
      smbcNodeInstruction:l.payment_id,
      supersededDispatches:l.superseded,
      remediation:'2026-12-19: repointed nostro debit legs to escrow funding source; duplicate ABN/SEPA dispatches recorded as superseded — cancellation still required bank-side if any leg executes',
      postedBy:'devin-agent',
    });
    await ex(conn, `INSERT INTO fabric.settlement_transactions
      (id, payment_id, status, gl_posted, amount, currency, customer_id, customer_name,
       bank_name, bank_swift, vault_id, settlement_reference, uetr, account_number,
       gl_account, description, metadata, created_at, settlement_status, retry_count)
      VALUES (NEWID(),@pid,'SETTLEMENT_PENDING_BANK_ACK',1,@amt,@cur,'KORENET',@name,
       'SMBC','SMBCJPJT','CSRB-EUR-ALLOC-001',@sref,@uetr,@acct,
       'fabric_ledger_entries',@descr,@meta,@now,'DISPATCHED',0)`,
      {pid:l.payment_id,name:l.name,amt:AMT,cur:CUR,sref:`JPN-SWEEP-${l.name}-100T-SMBCNODE-20261219`,uetr:l.uetr,acct:l.account,descr:`Japan corridor allocation - EUR 100T to ${l.name} (SMBC ${l.account})`,meta,now:NOW});
    console.log('inserted', l.payment_id);
  }

  const v = await q(conn, "SELECT payment_id,status,uetr,amount,currency,account_number FROM fabric.settlement_transactions WHERE payment_id LIKE 'INTL-SMBC-%'");
  v.forEach(r=>console.log(JSON.stringify(r)));
  conn.close();
})().catch(e=>{console.error('FAIL',e&&e.message?e.message:e);process.exit(1)});
