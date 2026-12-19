/*
 * RETIRED (PostgreSQL retirement): the Postgres mirror this job maintained no
 * longer exists — Azure SQL (KoreNetProd) is authoritative and nothing
 * consumes the mirror. The Helm chart is disabled (escrow-mirror-sync.enabled=false).
 * Retained as provenance of the completed dual-write cleanup.
 *
 * escrow-mirror-sync: one-way reconcile of escrow.EscrowSettlements
 * (Azure SQL, authoritative) -> public."EscrowSettlements" (Postgres mirror).
 *
 * The API estate flipped to SQL Server as the system of record; nothing pushes
 * writes to the Postgres mirror, so it goes stale. This job re-aligns the
 * mirror: UPDATE divergent rows, INSERT missing rows. It never deletes rows
 * that exist only in PG (extra rows are reported, not removed).
 *
 * Env:
 *   ConnectionStrings__FabricSqlDb  ADO CS, e.g. Server=..;Authentication=Active Directory Service Principal;User Id=..;Password=..
 *   KORENET_PG_CONNECTION_STRING    ADO-style (Host=..;Username=..;Password=..) or postgres:// URL
 *   AZURE_TENANT_ID                 tenant for SP auth (falls back to 'common')
 *   SYNC_BATCH_LIMIT                optional cap on rows compared per run (0 = all)
 */

const sql = require('mssql');
const { Client } = require('pg');

const TABLE_SQL = 'escrow.EscrowSettlements';
const TABLE_PG = 'public."EscrowSettlements"';
const KEY = 'EscrowId';

function parseAdo(cs) {
  const out = {};
  for (const part of cs.split(';')) {
    const i = part.indexOf('=');
    if (i <= 0) continue;
    out[part.slice(0, i).trim().toLowerCase()] = part.slice(i + 1).trim();
  }
  return out;
}

function sqlConfig() {
  const raw = process.env['ConnectionStrings__FabricSqlDb'] || process.env['KORENET_SQL_CONNECTION_STRING'];
  if (!raw) throw new Error('missing ConnectionStrings__FabricSqlDb');
  const p = parseAdo(raw);
  const server = (p['server'] || '').replace(/^tcp:/, '').split(',')[0];
  return {
    server,
    options: {
      port: 1433,
      database: p['database'],
      encrypt: true,
      trustServerCertificate: /true|yes/i.test(p['trustservercertificate'] || 'false'),
      connectTimeout: 30000,
      requestTimeout: 180000,
      rowCollectionOnRequestCompletion: true
    },
    authentication: {
      type: 'azure-active-directory-service-principal-secret',
      options: {
        clientId: p['user id'] || p['uid'],
        clientSecret: p['password'] || p['pwd'],
        tenantId: process.env.AZURE_TENANT_ID || 'common'
      }
    }
  };
}

function pgConfig() {
  const raw = process.env.KORENET_PG_CONNECTION_STRING;
  if (!raw) throw new Error('missing KORENET_PG_CONNECTION_STRING');
  if (/^postgres(ql)?:\/\//i.test(raw)) return { connectionString: raw };
  const p = parseAdo(raw);
  const get = (...ks) => ks.map(k => p[k]).find(v => v !== undefined);
  return {
    host: get('host', 'server'),
    port: parseInt(get('port') || '5432', 10),
    database: get('database'),
    user: get('username', 'user id', 'uid'),
    password: get('password', 'pwd'),
    ssl: { rejectUnauthorized: false }
  };
}

const NUMERIC_RE = /^-?\d+(\.\d+)?$/;

function normNumeric(s) {
  // canonical decimal string: '100.5000' -> '100.5', '100' -> '100'
  if (!s.includes('.')) return s;
  return s.replace(/0+$/, '').replace(/\.$/, '');
}

function norm(v) {
  if (v === null || v === undefined) return null;
  if (v instanceof Date) return v.getTime();
  if (Buffer.isBuffer(v)) return v.toString('hex');
  if (typeof v === 'number') return normNumeric(String(v));
  if (typeof v === 'object' && typeof v.toString === 'function') v = v.toString();
  if (typeof v === 'string' && NUMERIC_RE.test(v)) return normNumeric(v);
  return v;
}

async function fetchSqlRows() {
  const pool = await sql.connect(sqlConfig());
  try {
    const rs = await pool.request().query(`SELECT * FROM ${TABLE_SQL}`);
    const cols = rs.recordset.columns ? Object.keys(rs.recordset.columns) : Object.keys(rs.recordset[0] || {});
    const rows = new Map();
    for (const r of rs.recordset) rows.set(String(r[KEY]), r);
    return { rows, cols };
  } finally {
    await pool.close();
  }
}

async function run() {
  const t0 = Date.now();
  const { rows: sqlRows, cols } = await fetchSqlRows();
  const pg = new Client(pgConfig());
  await pg.connect();

  let updated = 0, inserted = 0, extra = 0;
  const fieldDiffs = {};
  try {
    const res = await pg.query(`SELECT * FROM ${TABLE_PG}`);
    const pgRows = new Map(res.rows.map(r => [String(r[KEY]), r]));

    await pg.query('BEGIN');
    for (const [id, s] of sqlRows) {
      const g = pgRows.get(id);
      if (!g) {
        const names = cols.map(c => `"${c}"`).join(', ');
        const marks = cols.map((_, i) => `$${i + 1}`).join(', ');
        await pg.query(`INSERT INTO ${TABLE_PG} (${names}) VALUES (${marks})`, cols.map(c => s[c]));
        inserted++;
        continue;
      }
      const diffs = cols.filter(c => norm(s[c]) !== norm(g[c]));
      if (diffs.length) {
        const sets = diffs.map((c, i) => `"${c}"=$${i + 1}`).join(', ');
        await pg.query(`UPDATE ${TABLE_PG} SET ${sets} WHERE "${KEY}"=$${diffs.length + 1}`,
          [...diffs.map(c => s[c]), id]);
        updated++;
        for (const d of diffs) fieldDiffs[d] = (fieldDiffs[d] || 0) + 1;
      }
    }
    await pg.query('COMMIT');
    for (const id of pgRows.keys()) if (!sqlRows.has(id)) extra++;
  } catch (e) {
    await pg.query('ROLLBACK').catch(() => {});
    throw e;
  } finally {
    await pg.end();
  }

  console.log(JSON.stringify({
    ok: true,
    job: 'escrow-mirror-sync',
    sqlRows: sqlRows.size,
    updated, inserted, extraInPg: extra,
    fieldDiffs,
    durationMs: Date.now() - t0,
    at: new Date().toISOString()
  }));
}

run().catch(e => {
  console.error(JSON.stringify({ ok: false, job: 'escrow-mirror-sync', error: String(e && e.message || e) }));
  process.exit(1);
});
