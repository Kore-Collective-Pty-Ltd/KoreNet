// SUPERSEDED POST-CUTOVER (2026-10): PG-era helper built on pg-promise
// against the decommissioned Postgres estate. The SQL Server authority
// (KoreNetProd) does not carry these tables. Retained for audit history.
throw new Error('RETIRED: PostgreSQL-era module — superseded by Azure SQL (KoreNetProd)');

require('dotenv').config();
const axios = require('axios');
const sleep = ms => new Promise(r => setTimeout(r, ms));

const isProduction = process.env.NODE_ENV === 'production' || process.env.KORENET_PRODUCTION === '1';

async function postCustomerHard({ pid, uetr, dda, amount, currency }) {
  const idem = `${pid}:${uetr}:hardpost`;
  const skipHttp = process.env.SKIP_HTTP === '1';
  const skipDb = process.env.NO_DB === '1';

  if (isProduction && (skipDb || skipHttp)) {
    throw new Error('post_customer_hard: NO_DB/SKIP_HTTP simulation is forbidden in production');
  }

  if (skipDb) {
    console.log('post_customer_hard: NO_DB=1, simulating success (dev only)');
    return { already: false, success: true, resp: { simulated: true, skipDb: true } };
  }

  const db = require('./db');
  const existing = await db.oneOrNone('SELECT status FROM cbs_posts WHERE idem = $1', [idem]);
  if (existing && existing.status === 'success') return { already: true };

  await db.none(`
    INSERT INTO cbs_posts(idem, pid, uetr, dda, amount, currency, status, attempts, last_try)
    VALUES ($1,$2,$3,$4,$5,$6,'in_progress',0,now())
    ON CONFLICT (idem) DO NOTHING
  `, [idem, pid, uetr, dda, amount, currency]);

  const url = (process.env.CBS_HARD_POST_URL || '').replace(/\/$/, '') + '/v1/hard-post';
  const payload = { dda, amount, currency, reference: uetr, metadata: { pid } };

  for (let attempt = 1; attempt <= 3; attempt++) {
    try {
      let respData;
      if (skipHttp) {
        respData = { simulated: true, skipHttp: true };
      } else {
        if (!url.includes('/v1/hard-post') || !process.env.CBS_HARD_POST_URL) {
          throw new Error('CBS_HARD_POST_URL is required for live hard-post');
        }
        const resp = await axios.post(url, payload, {
          headers: {
            'Idempotency-Key': idem,
            'Authorization': `Bearer ${process.env.CBS_KEY || ''}`
          },
          timeout: 10000,
          validateStatus: s => s >= 200 && s < 500
        });
        if (resp.status >= 300) throw new Error(`CBS ${resp.status}: ${JSON.stringify(resp.data).slice(0, 300)}`);
        respData = resp.data;
      }

      await db.none(
        'UPDATE cbs_posts SET status=$1, attempts=$2, last_try=now(), response=$4 WHERE idem=$3',
        ['success', attempt, idem, respData]
      );
      return { already: false, success: true, resp: respData };
    } catch (err) {
      await db.none('UPDATE cbs_posts SET attempts = attempts + 1, last_try=now() WHERE idem=$1', [idem]);
      if (attempt < 3) await sleep(500 * attempt);
      else {
        await db.none('UPDATE cbs_posts SET status=$1 WHERE idem=$2', ['failed', idem]);
        throw new Error('CBS hard post failed after retries: ' + err.message);
      }
    }
  }
}

module.exports = { postCustomerHard };
