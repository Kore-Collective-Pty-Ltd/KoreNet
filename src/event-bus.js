require('dotenv').config();

let Redis;
try { Redis = require('ioredis'); } catch (_) {}

function makeRedis() {
  if (process.env.NO_REDIS === '1') return null;
  const url = process.env.REDIS_URL || '';
  if (!Redis || !url) return null;
  // ioredis supports redis:// and rediss:// natively (TLS on rediss)
  return new Redis(url, {
    lazyConnect: true,
    maxRetriesPerRequest: 2,
  });
}

const pub = makeRedis();

async function emitEvent(type, payload) {
  const event = { type, payload, ts: new Date().toISOString() };
  // Publish to Redis (if configured)
  if (pub) {
    try {
      if (pub.status !== 'ready') await pub.connect();
      await pub.publish(`events:${type}`, JSON.stringify(event));
    } catch (e) {
      console.warn('event-bus publish failed, falling back to console:', e.message);
      console.log('[EVENT:fallback]', JSON.stringify(event));
    }
  } else {
    console.log('[EVENT:console]', JSON.stringify(event));
  }

  // Also persist to DB if available
  try {
    if (process.env.NO_DB === '1') return;
    const db = require('./db');
    if (await db.tableExists('public', 'visibility_events')) {
      await db.none(
        `INSERT INTO visibility_events(type, payload, pid, uetr) VALUES ($1, $2, $3, $4)`,
        [type, payload, payload.pid || '', payload.uetr || '']
      );
    }
  } catch (err) {
    console.warn('Event DB persist failed:', err.message);
  }
}

module.exports = { emitEvent };