require('dotenv').config();
let Redis;
try { Redis = require('ioredis'); } catch (_) {}

function awaitEvent(eventName, correlation, timeoutMs = 30000) {
  return new Promise(async (resolve, reject) => {
    if (process.env.NO_REDIS === '1' || !Redis || !process.env.REDIS_URL) {
      return reject(new Error('Redis unavailable for awaitEvent'));
    }
    const sub = new Redis(process.env.REDIS_URL, { lazyConnect: true });
    const channel = `waiter:${eventName}:${correlation}`;
    const timer = setTimeout(() => {
      try { sub.disconnect(); } catch (_) {}
      reject(new Error('timeout waiting for ' + eventName));
    }, timeoutMs);

    try {
      if (sub.status !== 'ready') await sub.connect();
      await sub.subscribe(channel);
      sub.on('message', (ch, msg) => {
        if (ch === channel) {
          clearTimeout(timer);
          try { sub.disconnect(); } catch (_) {}
          resolve(JSON.parse(msg));
        }
      });
    } catch (err) {
      clearTimeout(timer);
      try { sub.disconnect(); } catch (_) {}
      reject(err);
    }
  });
}

module.exports = { awaitEvent };

