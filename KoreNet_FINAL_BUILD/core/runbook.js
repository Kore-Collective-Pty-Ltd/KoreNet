'use strict';

const { MANIFEST } = require('./manifest');
const { createLogger } = require('./logger');

const log = createLogger('runbook-registry');

/**
 * Registers the MEGA PAC runbook and its flows. Registration is in-memory and
 * declarative — it records that the orchestrator is bound to the manifest's
 * named flows. Actual state-changing runbook execution is performed only via
 * the gated runbooks.execute MCP tool with an exact confirmation phrase.
 */
function registerRunbook() {
  const registry = {
    name: MANIFEST.runbook.name,
    flows: new Map(),
    registeredAt: new Date().toISOString(),
  };

  for (const flow of MANIFEST.runbook.flows) {
    registry.flows.set(flow, { name: flow, registered: true });
  }

  log.info('runbook registered', {
    name: registry.name,
    flows: [...registry.flows.keys()],
  });

  return {
    name: registry.name,
    isRegistered: () => registry.flows.size === MANIFEST.runbook.flows.length,
    hasFlow: (flow) => registry.flows.has(flow),
    flows: () => [...registry.flows.keys()],
    registeredAt: registry.registeredAt,
  };
}

module.exports = { registerRunbook };
