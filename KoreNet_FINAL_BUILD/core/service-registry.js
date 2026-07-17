'use strict';

const { MANIFEST } = require('./manifest');
const { buildServices } = require('./services');
const { createLogger } = require('./logger');

const log = createLogger('service-registry');

/**
 * Starts services in the manifest startup order, tracks healthchecks, and
 * evaluates the preflight gate. Required services that fail to start abort
 * the boot; optional services (e.g. wise_connector) degrade gracefully.
 */
function createServiceRegistry(ctx) {
  const impls = buildServices();
  const byName = new Map();
  const declaredByName = new Map(MANIFEST.services.map((s) => [s.name, s]));

  async function startAll() {
    for (const name of MANIFEST.startupOrder) {
      const decl = declaredByName.get(name);
      const impl = impls[name];
      if (!decl || !impl) {
        throw new Error(`service "${name}" declared in startupOrder is not implemented`);
      }
      try {
        await impl.start(ctx);
        byName.set(name, impl);
      } catch (err) {
        if (decl.required) {
          log.critical(`required service failed to start: ${name}`, { service: name, error: err.message });
          throw err;
        }
        log.medium(`optional service degraded: ${name}`, { service: name, error: err.message });
        byName.set(name, impl); // tracked but unhealthy
      }
    }
    return byName;
  }

  function healthSnapshot() {
    const snapshot = {};
    for (const [name, impl] of byName.entries()) {
      snapshot[impl.healthcheckName] = impl.isHealthy();
    }
    return snapshot;
  }

  /**
   * Preflight gate: every manifest preflightChecks healthcheck must be true.
   * Returns { passed, failed: [...] } — never throws so caller can route the
   * failure through onFailure.
   */
  function runPreflight() {
    const snapshot = healthSnapshot();
    const failed = MANIFEST.preflightChecks.filter((check) => snapshot[check] !== true);
    const passed = failed.length === 0;
    if (passed) {
      log.info('preflight passed', { checks: MANIFEST.preflightChecks.length });
    } else {
      log.high('preflight failed', { failed });
    }
    return { passed, failed, snapshot };
  }

  function get(name) {
    return byName.get(name);
  }

  return { startAll, runPreflight, healthSnapshot, get };
}

module.exports = { createServiceRegistry };
