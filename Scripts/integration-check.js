// SUPERSEDED POST-CUTOVER (2026-10): PG-era helper built on pg-promise
// against the decommissioned Postgres estate. The SQL Server authority
// (KoreNetProd) does not carry these tables. Retained for audit history.
throw new Error('RETIRED: PostgreSQL-era module — superseded by Azure SQL (KoreNetProd)');

require('dotenv').config();

(async () => {
  const result = { postgres: null, redis: null };
  try {
    const db = require('../src/db');
    const row = await db.one('select 1 as ok');
    result.postgres = row.ok === 1 ? 'ok' : 'unexpected';
  } catch (e) {
    result.postgres = `error: ${e.message}`;
  }

  try {
    if (process.env.REDIS_URL && process.env.NO_REDIS !== '1') {
      const Redis = require('ioredis');
      const r = new Redis(process.env.REDIS_URL, { lazyConnect: true });
      if (r.status !== 'ready') await r.connect();
      const pong = await r.ping();
      await r.disconnect();
      result.redis = pong;
    } else {
      result.redis = 'skipped';
    }
  } catch (e) {
    result.redis = `error: ${e.message}`;
  }

  console.log('Integration check:', result);
  process.exit(result.postgres === 'ok' && (result.redis === 'PONG' || result.redis === 'skipped') ? 0 : 1);
})();