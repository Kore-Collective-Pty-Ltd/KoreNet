'use strict';

const { createLogger } = require('./logger');

/**
 * Service implementations for the MEGA PAC runtime.
 *
 * Each service exposes:
 *   - start(ctx): bring the service up
 *   - healthcheck(): boolean — maps to the manifest healthcheck name
 *
 * These are deterministic operational stubs. They do NOT execute real
 * payments, settlements or ledger mutations. State-changing settlement is
 * only ever performed through the gated runbook executor.
 */
function defineService(name, healthcheckName, startFn) {
  let healthy = false;
  const log = createLogger(`svc-${name}`);
  return {
    name,
    healthcheckName,
    isHealthy: () => healthy,
    async start(ctx) {
      try {
        if (typeof startFn === 'function') {
          await startFn(ctx, log);
        }
        healthy = true;
        log.info(`${name} started`, { healthcheck: healthcheckName });
        return true;
      } catch (err) {
        healthy = false;
        ctx.eventbus.publishError({
          category: 'infrastructure',
          severity: 'HIGH',
          code: 'SERVICE_START_FAILED',
          message: `${name} failed to start: ${err.message}`,
          source: `svc-${name}`,
          context: { service: name },
        });
        throw err;
      }
    },
  };
}

/**
 * Builds the full set of services keyed by name. The registry consumes the
 * manifest startup order and pairs each declared service with its impl here.
 */
function buildServices() {
  return {
    eventbus_connector: defineService('eventbus_connector', 'eventbus_connected', async (ctx) => {
      // eventbus is constructed in launch; presence is the readiness signal.
      if (!ctx.eventbus) throw new Error('eventbus not constructed');
    }),
    teams_notifier: defineService('teams_notifier', 'teams_webhooks_configured', async (ctx) => {
      if (!ctx.manifest.teams.channels.length) throw new Error('no teams channels configured');
    }),
    config_loader: defineService('config_loader', 'config_loaded', async (ctx) => {
      if (!ctx.config) throw new Error('config not loaded');
    }),
    ledger_service: defineService('ledger_service', 'ledger_ready'),
    customer_visibility_service: defineService('customer_visibility_service', 'customer_visibility_ready'),
    bank_visibility_service: defineService('bank_visibility_service', 'bank_visibility_ready'),
    compliance_service: defineService('compliance_service', 'compliance_ready'),
    preclearance_service: defineService('preclearance_service', 'preclearance_ready'),
    bank_api_validation_service: defineService('bank_api_validation_service', 'bank_api_validation_ready'),
    ncd_iso_validator: defineService('ncd_iso_validator', 'ncd_iso_validator_ready'),
    liquidity_prediction_engine: defineService('liquidity_prediction_engine', 'liquidity_prediction_ready'),
    routing_engine: defineService('routing_engine', 'routing_ready'),
    wise_connector: defineService('wise_connector', 'wise_ready'),
    bank_feed_ingestion: defineService('bank_feed_ingestion', 'bank_feed_ready'),
    atomic_settlement_engine: defineService('atomic_settlement_engine', 'atomic_settlement_ready'),
    reconciliation_engine: defineService('reconciliation_engine', 'reconciliation_ready'),
    anomaly_detection_engine: defineService('anomaly_detection_engine', 'anomaly_detection_ready'),
    self_healing_engine: defineService('self_healing_engine', 'self_healing_ready'),
    dispute_engine: defineService('dispute_engine', 'dispute_engine_ready'),
    proof_generator: defineService('proof_generator', 'proof_generator_ready'),
    dashboard_projector: defineService('dashboard_projector', 'dashboard_ready'),
  };
}

module.exports = { buildServices };
