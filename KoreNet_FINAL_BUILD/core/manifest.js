'use strict';

/**
 * Single source of truth for the KoreNet MEGA PAC runtime.
 * Mirrors the MEGA PAC installer manifest. Every controller, registry and
 * verification step reads from this object so behaviour stays deterministic.
 */
const MANIFEST = Object.freeze({
  name: 'KoreNet MEGA PAC',
  version: '1.0',
  mode: 'production',

  masterControls: Object.freeze({
    atomicSettlementRequired: true,
    noSilentFailures: true,
    enforceCustomerVisibility: true,
    enforceBankVisibility: true,
    enforceISOCompliance: true,
    enforceLiquidityValidation: true,
    requireLegalFinality: true,
    requireProofGeneration: true,
  }),

  runbook: Object.freeze({
    name: 'KoreNet MEGA PAC Runbook',
    flows: Object.freeze([
      'payment_flow',
      'failover_flow',
      'self_healing_flow',
      'reconciliation_flow',
      'liquidity_flow',
      'iso_flow',
      'settlement_flow',
      'escalation_flow',
    ]),
  }),

  // name, required, healthcheck — declared in startup order.
  services: Object.freeze([
    { name: 'eventbus_connector', required: true, healthcheck: 'eventbus_connected' },
    { name: 'teams_notifier', required: true, healthcheck: 'teams_webhooks_configured' },
    { name: 'config_loader', required: true, healthcheck: 'config_loaded' },
    { name: 'ledger_service', required: true, healthcheck: 'ledger_ready' },
    { name: 'customer_visibility_service', required: true, healthcheck: 'customer_visibility_ready' },
    { name: 'bank_visibility_service', required: true, healthcheck: 'bank_visibility_ready' },
    { name: 'compliance_service', required: true, healthcheck: 'compliance_ready' },
    { name: 'preclearance_service', required: true, healthcheck: 'preclearance_ready' },
    { name: 'bank_api_validation_service', required: true, healthcheck: 'bank_api_validation_ready' },
    { name: 'ncd_iso_validator', required: true, healthcheck: 'ncd_iso_validator_ready' },
    { name: 'liquidity_prediction_engine', required: true, healthcheck: 'liquidity_prediction_ready' },
    { name: 'routing_engine', required: true, healthcheck: 'routing_ready' },
    { name: 'wise_connector', required: false, healthcheck: 'wise_ready' },
    { name: 'bank_feed_ingestion', required: true, healthcheck: 'bank_feed_ready' },
    { name: 'atomic_settlement_engine', required: true, healthcheck: 'atomic_settlement_ready' },
    { name: 'reconciliation_engine', required: true, healthcheck: 'reconciliation_ready' },
    { name: 'anomaly_detection_engine', required: true, healthcheck: 'anomaly_detection_ready' },
    { name: 'self_healing_engine', required: true, healthcheck: 'self_healing_ready' },
    { name: 'dispute_engine', required: true, healthcheck: 'dispute_engine_ready' },
    { name: 'proof_generator', required: true, healthcheck: 'proof_generator_ready' },
    { name: 'dashboard_projector', required: true, healthcheck: 'dashboard_ready' },
  ]),

  startupOrder: Object.freeze([
    'eventbus_connector',
    'teams_notifier',
    'config_loader',
    'ledger_service',
    'customer_visibility_service',
    'bank_visibility_service',
    'compliance_service',
    'preclearance_service',
    'bank_api_validation_service',
    'ncd_iso_validator',
    'liquidity_prediction_engine',
    'routing_engine',
    'wise_connector',
    'bank_feed_ingestion',
    'atomic_settlement_engine',
    'reconciliation_engine',
    'anomaly_detection_engine',
    'self_healing_engine',
    'dispute_engine',
    'proof_generator',
    'dashboard_projector',
  ]),

  preflightChecks: Object.freeze([
    'eventbus_connected',
    'teams_webhooks_configured',
    'config_loaded',
    'ledger_ready',
    'customer_visibility_ready',
    'bank_visibility_ready',
    'compliance_ready',
    'preclearance_ready',
    'bank_api_validation_ready',
    'ncd_iso_validator_ready',
    'liquidity_prediction_ready',
    'routing_ready',
    'atomic_settlement_ready',
    'reconciliation_ready',
    'self_healing_ready',
    'dashboard_ready',
  ]),

  policies: Object.freeze({
    transactionContract: Object.freeze({
      requiredSteps: Object.freeze([
        'payment_detected',
        'visibility_verified',
        'compliance_verified',
        'preclearance_verified',
        'bank_api_validated',
        'liquidity_predicted',
        'bank_selected',
        'pacs_validated',
        'precommit_locked',
        'pacs_sent',
        'pacs_accepted',
        'contract_confirmed',
        'hash_linked',
        'beneficiary_confirmed',
        'legal_finality',
        'proof_generated',
        'final_event_emitted',
      ]),
    }),
    failoverContract: Object.freeze({
      allowedTriggers: Object.freeze([
        'bank_api_failed',
        'bank_timeout',
        'pacs_rejected',
        'liquidity_low',
      ]),
      requiredActions: Object.freeze([
        'revalidate_visibility',
        'revalidate_preclearance',
        'revalidate_bank_api',
        'rerun_liquidity_prediction',
        'select_next_bank',
        'regenerate_iso_context',
      ]),
    }),
    selfHealingContract: Object.freeze({
      allowedTriggers: Object.freeze([
        'webhook_delay',
        'ledger_desync',
        'transient_api_timeout',
        'bank_feed_delay',
      ]),
      boundaries: Object.freeze({
        forbidPostFinalityHealing: true,
        forbidComplianceBypass: true,
        forbidDuplicateSettlement: true,
      }),
    }),
  }),

  routing: Object.freeze({
    mode: 'MAX_COMPLIANCE',
    requireLiquidityPrediction: true,
    failoverEnabled: true,
    maxBanksPerRoute: 3,
  }),

  ncd: Object.freeze({
    requireISOValidation: true,
    requireBankIsoProfileMatch: true,
    requireLiquidityCapableRoute: true,
    blockOnInvalidPACS: true,
  }),

  atomicSettlement: Object.freeze({
    enabled: true,
    finalityRequires: Object.freeze([
      'bankStatusAccepted',
      'contractStatusConfirmed',
      'hashLinked',
      'legalFinality',
    ]),
  }),

  eventbus: Object.freeze({
    required: true,
    topics: Object.freeze({
      payment: 'korenet-payment-errors',
      settlement: 'korenet-settlement-errors',
      compliance: 'korenet-compliance-errors',
      infrastructure: 'korenet-infrastructure-errors',
      vault: 'korenet-vault-errors',
    }),
  }),

  teams: Object.freeze({
    required: true,
    channels: Object.freeze([
      'Payment Errors',
      'Settlement Errors',
      'Compliance Errors',
      'Infrastructure Errors',
      'Vault Errors',
      'Settlement Ops',
    ]),
  }),

  dashboard: Object.freeze({
    required: true,
    fields: Object.freeze([
      'selectedBank',
      'bic',
      'preCleared',
      'bankAPIValidated',
      'liquidityProbability',
      'isoStatus',
      'bankStatus',
      'contractStatus',
      'hashLinked',
      'legalFinality',
      'settlementStatus',
      'selfHealingState',
      'proofStatus',
    ]),
  }),

  postInstallVerification: Object.freeze([
    'verify_runbook_registered',
    'verify_orchestrator_registered',
    'verify_eventbus_routes',
    'verify_teams_routes',
    'verify_atomic_controls',
    'verify_failover_controls',
    'verify_ncd_iso_controls',
    'verify_liquidity_prediction_controls',
    'verify_self_healing_boundaries',
    'verify_dashboard_projection',
  ]),

  onFailure: Object.freeze([
    'emit_infrastructure_error',
    'notify_teams',
    'block_new_transactions',
  ]),
});

module.exports = { MANIFEST };
