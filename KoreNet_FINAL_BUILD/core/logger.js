'use strict';

const crypto = require('crypto');

/**
 * Structured JSON logger.
 * Every line carries correlationId, severity, timestamp and source — per the
 * KoreNet code generation standards. No bare console.log in runtime paths.
 */
const SEVERITIES = Object.freeze(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL', 'INFO']);

function newCorrelationId() {
  return crypto.randomUUID();
}

function emit(severity, source, message, context, correlationId) {
  const record = {
    timestamp: new Date().toISOString(),
    severity: SEVERITIES.includes(severity) ? severity : 'INFO',
    source,
    correlationId: correlationId || newCorrelationId(),
    message,
    context: context || {},
  };
  // Single structured line to stdout. CRITICAL/HIGH also flagged on stderr.
  const line = JSON.stringify(record);
  if (severity === 'CRITICAL' || severity === 'HIGH') {
    process.stderr.write(line + '\n');
  } else {
    process.stdout.write(line + '\n');
  }
  return record;
}

function createLogger(source) {
  return {
    info: (msg, ctx, cid) => emit('INFO', source, msg, ctx, cid),
    low: (msg, ctx, cid) => emit('LOW', source, msg, ctx, cid),
    medium: (msg, ctx, cid) => emit('MEDIUM', source, msg, ctx, cid),
    high: (msg, ctx, cid) => emit('HIGH', source, msg, ctx, cid),
    critical: (msg, ctx, cid) => emit('CRITICAL', source, msg, ctx, cid),
  };
}

module.exports = { createLogger, newCorrelationId };
