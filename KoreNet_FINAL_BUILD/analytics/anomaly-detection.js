'use strict';

/**
 * Anomaly detection engine.
 *
 * Flags transaction states that deviate from expected invariants. It is
 * advisory: it raises anomalies for routing/escalation but never silently
 * mutates a transaction.
 */
function detect(state) {
  const anomalies = [];

  if (state.amount != null && Number(state.amount) <= 0) {
    anomalies.push({ code: 'NON_POSITIVE_AMOUNT', severity: 'HIGH' });
  }
  if (state.liquidityProbability != null && state.liquidityProbability < 0.5) {
    anomalies.push({ code: 'LOW_LIQUIDITY_PROBABILITY', severity: 'MEDIUM' });
  }
  if (state.bankStatus === 'accepted' && !state.bankAPIValidated) {
    anomalies.push({ code: 'ACCEPTED_WITHOUT_VALIDATION', severity: 'CRITICAL' });
  }
  if (state.legalFinality && !state.hashLinked) {
    anomalies.push({ code: 'FINALITY_WITHOUT_HASHLINK', severity: 'CRITICAL' });
  }
  if (state.settlementStatus === 'settled' && state.contractStatus !== 'confirmed') {
    anomalies.push({ code: 'SETTLED_WITHOUT_CONTRACT', severity: 'CRITICAL' });
  }

  return { anomalies, clean: anomalies.length === 0 };
}

module.exports = { detect };
