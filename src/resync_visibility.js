#!/usr/bin/env node
// SUPERSEDED POST-CUTOVER (2026-10): PG-era helper built on pg-promise
// against the decommissioned Postgres estate. The SQL Server authority
// (KoreNetProd) does not carry these tables. Retained for audit history.

throw new Error('RETIRED: PostgreSQL-era module — superseded by Azure SQL (KoreNetProd)');

require('dotenv').config();

const args = require('minimist')(process.argv.slice(2), {
  boolean: ['no-db', 'no-redis', 'skip-http'],
  alias: {},
  default: {}
});

// Honor flags via env before requiring other modules
if (args['no-db']) process.env.NO_DB = '1';
if (args['no-redis']) process.env.NO_REDIS = '1';
if (args['skip-http']) process.env.SKIP_HTTP = '1';

const axios = require('axios');
const { emitEvent } = require('./event-bus');
const metrics = require('./metrics_server.js').metrics;

const db = process.env.NO_DB === '1' ? null : require('./db');

async function requestProjectionUpdate({ dda, uetr }) {
  const urlBase = (process.env.CBS_URL || '').replace(/\/$/, '');
  const url = `${urlBase}/v1/projection/refresh`;
  if (process.env.SKIP_HTTP === '1') {
    console.log('[dry-run] would POST', url, { dda, reference: uetr });
    return true;
  }
  try {
    await axios.post(url, { dda, reference: uetr }, {
      headers: { 'Authorization': `Bearer ${process.env.CBS_KEY || ''}` }
    });
    return true;
  } catch (err) {
    console.error('Projection update failed:', err.message);
    return false;
  }
}

async function clearAdministrativeHolds(pid, uetr) {
  if (!db) return { cleared: 0, skipped: true };
  const exists = await db.tableExists('public', 'account_holds');
  if (!exists) return { cleared: 0, skipped: true };
  const result = await db.result(`
    UPDATE account_holds
    SET active=false, cleared_by='resync', cleared_at=now()
    WHERE pid=$1 AND uetr=$2 AND active=true AND regulatory=false
  `, [pid, uetr], r => r.rowCount);
  return { cleared: result || 0, skipped: false };
}

async function resync(pid, uetr, dda, amount, currency) {
  if (!pid || !uetr || !dda) {
    console.error('Usage: node src/resync_visibility.js --pid=<PID> --uetr=<UETR> --dda=<DDA> [--amount=<AMOUNT>] [--currency=<CCY>] [--no-db] [--no-redis] [--skip-http]');
    process.exit(1);
  }
  const start = Date.now();
  try {
    // Check for hard_posted event in DB
    let alreadyHard = null;
    if (db && await db.tableExists('public', 'visibility_events')) {
      alreadyHard = await db.oneOrNone(
        'SELECT 1 FROM visibility_events WHERE type=$1 AND pid=$2 AND uetr=$3 LIMIT 1',
        ['cbs.customer_posting.hard_posted', pid, uetr]
      );
    }

    if (!alreadyHard) {
      console.log('Hard post missing, executing...');
      const { postCustomerHard } = require('./post_customer_hard');
      await postCustomerHard({ pid, uetr, dda, amount: Number(amount) || 0, currency: currency || 'USD' });
      // Optionally record synthetic hard_posted event
      await emitEvent('cbs.customer_posting.hard_posted', { pid, uetr, dda, amount, currency });
    } else {
      console.log('Hard post already completed');
    }

    // Projection update check
    let proj = null;
    if (db && await db.tableExists('public', 'visibility_events')) {
      proj = await db.oneOrNone(
        'SELECT 1 FROM visibility_events WHERE type=$1 AND pid=$2 AND uetr=$3 LIMIT 1',
        ['cbs.balance_projection.updated', pid, uetr]
      );
    }

    if (!proj) {
      console.log('Projection update missing, executing...');
      const success = await requestProjectionUpdate({ dda, uetr });
      if (!success) throw new Error('Projection update failed');
      await emitEvent('cbs.balance_projection.updated', { pid, uetr, dda });
    } else {
      console.log('Projection already updated');
    }

    const holds = await clearAdministrativeHolds(pid, uetr);
    console.log(`Administrative holds: ${holds.skipped ? 'skipped (table missing)' : `cleared ${holds.cleared}`}`);

    console.log('Emitting available_confirmed event...');
    await emitEvent('cbs.customer_visible.available_confirmed', {
      pid, uetr, dda, amount, currency, visible_at: new Date().toISOString()
    });

    const dur = (Date.now() - start) / 1000;
    if (metrics) metrics.resyncRuns.inc({ outcome: 'success' });
    if (metrics) metrics.visibilityWaitTime.observe({ status: 'success' }, dur);

    console.log('Resync completed successfully');
    process.exit(0);
  } catch (err) {
    console.error('Resync failed:', err.message || err);
    console.error('Stack trace:', err.stack);
    if (metrics) metrics.resyncRuns.inc({ outcome: 'error' });
    if (metrics) metrics.visibilityErrors.inc({ type: 'resync' });
    process.exit(1);
  }
}

const { pid, uetr, dda, amount, currency } = args;
resync(args.pid, args.uetr, args.dda, args.amount || 0, args.currency || 'USD');
