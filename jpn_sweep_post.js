const fs = require('fs');
const https = require('https');
const crypto = require('crypto');
const { Connection, Request, TYPES } = require('tedious');

const TENANT = process.env.AZURE_TENANT_ID;
const CLIENT_ID = process.env.AZURE_CLIENT_ID;
const FED_FILE = process.env.AZURE_FEDERATED_TOKEN_FILE;
const SERVER = 'korenet-sql-san-prod.database.windows.net';
const DB = 'KoreNetProd';

const AMT = 100000000000000;
const SRC = 'CSRB-EUR-ALLOC-001';
const CUR = 'EUR';
const NOW = new Date().toISOString();

const legs = [
  ['4108061', 'Marine Foundation (SMBC)', 'SMBC-4108061-MARINE-FOUNDATION',
   'LINK-SMBC-4108061', 'JPN-SWEEP-MARINE-FOUNDATION-100T-20261217'],
  ['3004005003', 'Kuochi Tsuda (SMBC escrow-linked account)', 'SMBC-3004005003-KUOCHI-TSUDA',
   'NOSTRO-SMBC-JPY-001', 'JPN-SWEEP-KUOCHI-TSUDA-100T-20261217'],
];

function sha(s) { return crypto.createHash('sha256').update(s).digest('hex'); }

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
      path: `/${TENANT}/oauth2/v2.0/token`,
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded', 'Content-Length': Buffer.byteLength(body) },
    }, res => {
      let d = '';
      res.on('data', c => d += c);
      res.on('end', () => { try { resolve(JSON.parse(d)); } catch (e) { reject(new Error('token parse: ' + d.slice(0, 200))); } });
    });
    req.on('error', reject);
    req.write(body); req.end();
  });
}

function bindParams(req, params) {
  for (const [k, v] of Object.entries(params)) {
    req.addParameter(k, TYPES.NVarChar, String(v));
  }
}

function execSql(conn, sql, params = {}) {
  return new Promise((resolve, reject) => {
    const req = new Request(sql, err => err ? reject(err) : resolve());
    bindParams(req, params);
    conn.execSql(req);
  });
}

function querySql(conn, sql, params = {}) {
  return new Promise((resolve, reject) => {
    const rows = [];
    const req = new Request(sql, err => err ? reject(err) : resolve(rows));
    bindParams(req, params);
    req.on('row', cols => {
      const o = {};
      cols.forEach(c => o[c.metadata.colName] = c.value);
      rows.push(o);
    });
    conn.execSql(req);
  });
}

(async () => {
  const tk = await postToken();
  if (!tk.access_token) { console.error('TOKEN FAIL', JSON.stringify(tk).slice(0, 400)); process.exit(1); }
  console.log('got access token');

  const conn = new Connection({
    server: SERVER, authentication: {
      type: 'azure-active-directory-access-token',
      options: { token: tk.access_token },
    },
    options: { database: DB, encrypt: true, trustServerCertificate: false, connectTimeout: 30000, requestTimeout: 120000 },
  });
  await new Promise((res, rej) => { conn.on('connect', res); conn.on('error', rej); conn.connect(); });
  console.log('connected');

  for (const [i, [acct, label, nostroRef, credAcct, ref]] of legs.entries()) {
    const eid = 'JPN-CR-' + String(i+1).padStart(2,'0') + '-' + ref.slice(-20);
    const meta = JSON.stringify({
      allocation: 'JAPAN-CONNECT-LEDGER-SWEEP', sourceVault: SRC, beneficiary: label,
      beneficiaryAccount: acct, nostroRef, amount: AMT, currency: CUR,
      instruction: 'owner-directed 2026-12-17: 100T EUR to each of 2 registered SMBC accounts; 100T EUR retained in escrow',
      postedBy: 'devin-agent',
    });
    const ex = await querySql(conn, "SELECT COUNT(*) c FROM fabric.fabric_ledger_entries WHERE reference=@ref", {ref});
    if (ex[0].c > 0) { console.log('GL credit exists, skip:', ref); continue; }
    await execSql(conn, `INSERT INTO fabric.fabric_ledger_entries
      (id, entry_id, entry_type, account_id, amount, currency, debit_account, credit_account,
       reference, description, ledger_hash, idempotency_key, payload_hash, correlation_id,
       execution_mode, metadata_json, created_at)
      VALUES (NEWID(),@eid,'CREDIT',@acct,@amt,@cur,@src,@cred,@ref,@descr,@lh,@ref,@ph,@cid,'LIVE',@meta,@now)`,
      { eid, acct, amt: AMT, cur: CUR, src: SRC, cred: credAcct, ref,
        descr: 'Japan corridor allocation - 100T EUR from escrow (ACE Global) - ' + label,
        lh: sha(`${eid}|${SRC}|${credAcct}|${AMT}|${CUR}`), ph: sha('payload' + eid),
        cid: crypto.randomUUID(), meta, now: NOW });
    console.log('GL credit:', ref);
  }

  for (const [acct, label, nostroRef, credAcct, ref] of legs) {
    const nex = await querySql(conn, "SELECT COUNT(*) c FROM fabric.nostro_ledger WHERE txn_id=@ref", {ref});
    if (nex[0].c > 0) { console.log('nostro pair exists, skip:', ref); continue; }
    for (const [dir, nref, mref] of [['DEBIT', SRC, nostroRef], ['CREDIT', nostroRef, SRC]]) {
      await execSql(conn, `INSERT INTO fabric.nostro_ledger
        (id, region, txn_id, amount, currency, direction, status, created_at, nostro_ref, mirror_ref)
        VALUES ((SELECT ISNULL(MAX(id),0)+1 FROM fabric.nostro_ledger),'EUROPE',@ref,@amt,@cur,@dir,'INITIATED',@now,@nref,@mref)`,
        { ref, amt: AMT, cur: CUR, dir, now: NOW, nref, mref });
    }
    console.log('nostro pair:', ref);
  }

  const marker = await querySql(conn, "SELECT COUNT(*) c FROM fabric.nostro_ledger WHERE txn_id='JPN-SWEEP-DEBIT-APPLIED-20261217'", {});
  if (marker[0].c > 0) {
    console.log('debit already applied, skipping vault debit + balance updates');
  } else {
    const balBefore = await querySql(conn, 'SELECT Balance FROM fabric.Vaults WHERE Id=@src', { src: SRC });
    console.log('source balance before:', balBefore[0] && balBefore[0].Balance);
    await execSql(conn, 'UPDATE fabric.Vaults SET Balance = Balance - @amt WHERE Id=@src', { amt: 2 * AMT, src: SRC });
    console.log('vault debit done');

    await execSql(conn, 'UPDATE fabric.linked_bank_accounts SET available_balance = available_balance + @amt WHERE id=@id', { amt: AMT, id: 'LINK-SMBC-4108061' });
    console.log('marine foundation balance updated');

    await execSql(conn, 'UPDATE fabric.nostro_accounts SET current_balance = current_balance + @amt WHERE nostro_account_id=@id', { amt: AMT, id: 'NOSTRO-SMBC-JPY-001' });
    console.log('smbc nostro balance updated');
    await execSql(conn, `INSERT INTO fabric.nostro_ledger
      (id, region, txn_id, amount, currency, direction, status, created_at, nostro_ref, mirror_ref)
      VALUES ((SELECT ISNULL(MAX(id),0)+1 FROM fabric.nostro_ledger),'EUROPE','JPN-SWEEP-DEBIT-APPLIED-20261217',@amt,@cur,'DEBIT','SETTLED',@now,'JPN-SWEEP','JPN-SWEEP')`,
      { amt: 2 * AMT, cur: CUR, now: NOW });
    console.log('debit marker written');
  }

  const v = await querySql(conn, 'SELECT Balance FROM fabric.Vaults WHERE Id=@src', { src: SRC });
  console.log('source balance after:', v[0] && v[0].Balance);
  const m = await querySql(conn, 'SELECT available_balance FROM fabric.linked_bank_accounts WHERE id=@id', { id: 'LINK-SMBC-4108061' });
  console.log('marine foundation after:', m[0] && m[0].available_balance);
  const n = await querySql(conn, 'SELECT current_balance FROM fabric.nostro_accounts WHERE nostro_account_id=@id', { id: 'NOSTRO-SMBC-JPY-001' });
  console.log('smbc nostro after:', n[0] && n[0].current_balance);
  const g = await querySql(conn, "SELECT COUNT(*) c FROM fabric.fabric_ledger_entries WHERE reference LIKE 'JPN-SWEEP-%'");
  console.log('gl entries:', g[0].c);
  const nn = await querySql(conn, "SELECT COUNT(*) c FROM fabric.nostro_ledger WHERE txn_id LIKE 'JPN-SWEEP-%'");
  console.log('nostro entries:', nn[0].c);

  conn.close();
})().catch(e => { console.error('FAIL', e && e.message ? e.message : e); process.exit(1); });
