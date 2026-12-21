'use strict';

const { MANIFEST } = require('./manifest');
const { createLogger, newCorrelationId } = require('./logger');

const log = createLogger('mcp-eventbus');

/**
 * Error routing surface. Maps an error category to its Service Bus topic and
 * guarantees the "no silent failures" master control: every caught error is
 * logged as structured JSON AND routed to the mapped topic.
 *
 * This is a runtime-local projection of the bus. Real publishing is performed
 * by the platform's eventbus.publish MCP tool / Service Bus binding; here we
 * record intent deterministically so the orchestrator never swallows an error.
 */
const CATEGORY_TO_TOPIC = MANIFEST.eventbus.topics;

const VALID_CATEGORIES = Object.keys(CATEGORY_TO_TOPIC);

function topicFor(category) {
  const topic = CATEGORY_TO_TOPIC[category];
  if (!topic) {
    // Unmapped category is itself an infrastructure error — never silent.
    return CATEGORY_TO_TOPIC.infrastructure;
  }
  return topic;
}

function createEventBus() {
  const published = [];

  function publishError({ category, severity, code, message, source, context, correlationId }) {
    const cid = correlationId || newCorrelationId();
    const cat = VALID_CATEGORIES.includes(category) ? category : 'infrastructure';
    const topic = topicFor(cat);
    const event = {
      correlationId: cid,
      severity: severity || 'HIGH',
      topic,
      source: source || 'mcp-runtime',
      timestamp: new Date().toISOString(),
      error: { code: code || 'UNSPECIFIED', message: message || '', category: cat },
      context: context || {},
    };
    published.push(event);
    log.high(`error routed to ${topic}`, { topic, code: event.error.code, category: cat }, cid);
    return event;
  }

  function publishEvent(topic, payload, correlationId) {
    const cid = correlationId || newCorrelationId();
    const event = { topic, payload, correlationId: cid, timestamp: new Date().toISOString() };
    published.push(event);
    return event;
  }

  return {
    publishError,
    publishEvent,
    topicFor,
    topics: CATEGORY_TO_TOPIC,
    history: () => published.slice(),
  };
}

module.exports = { createEventBus, CATEGORY_TO_TOPIC };
