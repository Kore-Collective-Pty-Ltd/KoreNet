const fs = require('fs');
const https = require('https');
const { Connection, Request, TYPES } = require('tedious');

const TENANT = process.env.AZURE_TENANT_ID;
const CLIENT_ID = process.env.AZURE_CLIENT_ID;
const FED_FILE = process.env.AZURE_FEDERATED_TOKEN_FILE;

function postToken() {
  return new Promise((resolve, reject) => {
    const assertion = fs.readFileSync(FED_FILE, 'utf8').trim();
    const body = new URLSearchParams({
      client_id: CLIENT_ID,
      client_assertion: assertion,
      client_assertion_type: 'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',
      scope: 'https://database.windows.net/.default',
      grant_type: 'client_credentials',
    }).toString();
    const req = https.request({
      hostname: 'login.microsoftonline.com',
      path: `/${TENANT}/oauth2/v2.0/token`, method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded', 'Content-Length': Buffer.byteLength(body) },
    }, res => { let d = ''; res.on('data', c => d += c); res.on('end', () => { try { resolve(JSON.parse(d)); } catch (e) { reject(e); } }); });
    req.on('error', reject); req.write(body); req.end();
  });
}
function bind(req, params) { for (const [k, v] of Object.entries(params)) req.addParameter(k, TYPES.NVarChar, String(v)); }
function execSql(conn, sql, params = {}) {
  return new Promise((resolve, reject) => {
    const req = new Request(sql, err => err ? reject(err) : resolve());
    bind(req, params); conn.execSql(req);
  });
}
function querySql(conn, sql, params = {}) {
  return new Promise((resolve, reject) => {
    const rows = [];
    const req = new Request(sql, err => err ? reject(err) : resolve(rows));
    bind(req, params);
    req.on('row', cols => { const o = {}; cols.forEach(c => o[c.metadata.colName] = c.value); rows.push(o); });
    conn.execSql(req);
  });
}

(async () => {
  const tk = await postToken();
  const conn = new Connection({
    server: 'korenet-sql-san-prod.database.windows.net',
    authentication: { type: 'azure-active-directory-access-token', options: { token: tk.access_token } },
    options: { database: 'KoreNetProd', encrypt: true, connectTimeout: 30000, requestTimeout: 120000 },
  });
  await new Promise((res, rej) => { conn.on('connect', res); conn.on('error', rej); conn.connect(); });
  console.log('connected');

  // 1) Repoint the SMBCNODE debit legs at the real funding source (escrow vault).
  await execSql(conn, `UPDATE fabric.nostro_ledger
    SET nostro_ref='CSRB-EUR-ALLOC-001'
    WHERE txn_id LIKE 'JPN-SWEEP-%SMBCNODE%' AND direction='DEBIT' AND nostro_ref='SMBC-SOV-PERPETUAL-F61C0A2E'`, {});
  console.log('debit refs repointed to escrow');

  // mirror_ref on the CREDIT legs should mirror the same funding source
  await execSql(conn, `UPDATE fabric.nostro_ledger
    SET mirror_ref='CSRB-EUR-ALLOC-001'
    WHERE txn_id LIKE 'JPN-SWEEP-%SMBCNODE%' AND direction='CREDIT' AND mirror_ref='SMBC-SOV-PERPETUAL-F61C0A2E'`, {});
  console.log('credit mirror refs repointed');

  // 2) Supersede the duplicate ABN-routed dispatch records: mark the
  //    RECONCILED escrow-funded pairs as the authoritative internal posting and
  //    annotate SMBCNODE pairs as the bank-leg dispatch representation.
  //    (status stays DISPATCHED — they are live bank instructions)

  // 3) Verify final nostro state for all JPN-SWEEP rows
  const v = await querySql(conn, "SELECT id,txn_id,direction,status,amount,currency,nostro_ref,mirror_ref FROM fabric.nostro_ledger WHERE txn_id LIKE 'JPN-SWEEP-%' ORDER BY id");
  v.forEach(r => console.log(JSON.stringify(r)));

  // 4) Check settlement_transactions for these UETRs/refs
  try {
    const st = await querySql(conn, "SELECT TOP 20 * FROM fabric.settlement_transactions WHERE CAST(metadata_json AS nvarchar(max)) LIKE '%JPN-SWEEP%' OR reference LIKE '%JPN-SWEEP%'", {});
    console.log('settlement_transactions matches:', st.length);
    st.forEach(r => console.log(JSON.stringify(r).slice(0, 400)));
  } catch (e) { console.log('settlement_transactions query failed:', e.message); }

  conn.close();
})().catch(e => { console.error('FAIL', e && e.message ? e.message : e); process.exit(1); });
