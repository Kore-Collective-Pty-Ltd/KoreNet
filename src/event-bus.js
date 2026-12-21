// SUPERSEDED POST-CUTOVER (2026-10): PG-era helper built on pg-promise
// against the decommissioned Postgres estate. The SQL Server authority
// (KoreNetProd) does not carry these tables. Retained for audit history.
throw new Error('RETIRED: PostgreSQL-era module — superseded by Azure SQL (KoreNetProd)');

/**
 * PRODUCTION ENFORCEMENT: KoreNet Event Bus — Azure Service Bus only.
 * No Redis pub/sub for eventing. No RabbitMQ. No in-cluster transports.
 * Azure-managed Redis is used for cache only, not as an event transport.
 */
require('dotenv').config();

let ServiceBusClient;
try { ({ ServiceBusClient } = require('@azure/service-bus')); } catch (_) {}

let _client = null;

function getServiceBusSender(topicOrQueue) {
  const connStr = process.env.SERVICEBUS_CONNECTION_STRING || '';
  if (!ServiceBusClient || !connStr) return null;

  if (!_client) {
    _client = new ServiceBusClient(connStr);
  }
  return _client.createSender(topicOrQueue);
}

async function emitEvent(type, payload) {
  const event = { type, payload, ts: new Date().toISOString() };
  const topicName = process.env.SERVICEBUS_EVENTS_TOPIC || 'korenet-events';

  // Publish to Azure Service Bus (primary and only transport)
  const sender = getServiceBusSender(topicName);
  if (sender) {
    try {
      await sender.sendMessages({
        body: event,
        subject: type,
        contentType: 'application/json',
        applicationProperties: {
          EventType: type,
          Source: 'korenet-node',
          Timestamp: event.ts,
          KoreId: (payload && payload.pid) || '',
        },
      });
    } catch (e) {
      console.warn('event-bus: Azure Service Bus publish failed, falling back to console:', e.message);
      console.log('[EVENT:fallback]', JSON.stringify(event));
    } finally {
      try { await sender.close(); } catch (_) {}
    }
  } else {
    // No Service Bus configured — log only (non-production or local dev)
    console.log('[EVENT:console]', JSON.stringify(event));
  }

  // Also persist to DB if available (Azure PostgreSQL)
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
