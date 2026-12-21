const fs = require('fs');
const https = require('https');
const { Connection, Request, TYPES } = require('tedious');

const TENANT = process.env.AZURE_TENANT_ID;
const CLIENT_ID = process.env.AZURE_CLIENT_ID;
const FED_FILE = process.env.AZURE_FEDERATED_TOKEN_FILE;
const SERVER = 'korenet-sql-san-prod.database.windows.net';
const DB = 'KoreNetProd';
const AMT = 100000000000000;
const CUR = 'EUR';
const NOW = new Date().toISOString();
const SRC = 'SMBC-SOV-PERPETUAL-F61C0A2E';

const legs = [
  ['JPN-SWEEP-MARINE-FOUNDATION-100T-SMBCNODE-20261219', 'SMBC-4108061-MARINE-FOUNDATION', 'INTL-SMBC-D622C3D96FB14269', '8d5f962e-12fc-4f86-8cc9-f8f3492b9fdc'],
  ['JPN-SWEEP-KUOCHI-TSUDA-100T-SMBCNODE-20261219', 'SMBC-3004005003-KUOCHI-TSUDA', 'INTL-SMBC-C9B36F0876F1423E', 'f9137dbc-7158-4560-b092-092bd8ef455a'],
];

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
    server: SERVER,
    authentication: { type: 'azure-active-directory-access-token', options: { token: tk.access_token } },
    options: { database: DB, encrypt: true, connectTimeout: 30000, requestTimeout: 120000 },
  });
  await new Promise((res, rej) => { conn.on('connect', res); conn.on('error', rej); conn.connect(); });
  console.log('connected');

  for (const [ref, beneRef, payId, uetr] of legs) {
    const ex = await querySql(conn, "SELECT COUNT(*) c FROM fabric.nostro_ledger WHERE txn_id=@ref", { ref });
    if (ex[0].c > 0) { console.log('exists, skip:', ref); continue; }
    for (const [dir, nref, mref] of [['DEBIT', SRC, beneRef], ['CREDIT', beneRef, SRC]]) {
      await execSql(conn, `INSERT INTO fabric.nostro_ledger
        (id, region, txn_id, amount, currency, direction, status, created_at, nostro_ref, mirror_ref)
        VALUES ((SELECT ISNULL(MAX(id),0)+1 FROM fabric.nostro_ledger),'JAPAN',@ref,@amt,@cur,@dir,'DISPATCHED',@now,@nref,@mref)`,
        { ref, amt: AMT, cur: CUR, dir, now: NOW, nref, mref });
    }
    console.log('hydrated:', ref, payId, uetr);
  }

  const v = await querySql(conn, "SELECT txn_id,direction,status,amount,currency,nostro_ref,mirror_ref FROM fabric.nostro_ledger WHERE txn_id LIKE 'JPN-SWEEP-%SMBCNODE%' ORDER BY id");
  v.forEach(r => console.log(JSON.stringify(r)));
  conn.close();
})().catch(e => { console.error('FAIL', e && e.message ? e.message : e); process.exit(1); });
