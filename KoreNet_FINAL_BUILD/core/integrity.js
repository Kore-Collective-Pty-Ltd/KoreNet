'use strict';

const crypto = require('crypto');
const { MANIFEST } = require('./manifest');

/**
 * Atomic settlement integrity controls.
 *
 * Enforces the manifest atomicSettlement.finalityRequires invariants and
 * provides deterministic hash-linking. Legal finality cannot be asserted
 * unless every required condition is met — there is no partial finality.
 */
const FINALITY_REQUIRES = MANIFEST.atomicSettlement.finalityRequires;

function hashLink(previousHash, payload) {
  const h = crypto.createHash('sha256');
  h.update(String(previousHash || 'GENESIS'));
  h.update('|');
  h.update(JSON.stringify(payload));
  return h.digest('hex');
}

/**
 * Evaluates whether legal finality is permitted for a transaction state.
 * state is expected to carry the finality condition flags.
 */
function evaluateFinality(state) {
  const conditions = {
    bankStatusAccepted: state.bankStatus === 'accepted',
    contractStatusConfirmed: state.contractStatus === 'confirmed',
    hashLinked: Boolean(state.hashLinked),
    legalFinality: Boolean(state.legalFinality),
  };
  const missing = FINALITY_REQUIRES.filter((req) => conditions[req] !== true);
  return { allowed: missing.length === 0, missing, conditions };
}

/**
 * Guards against duplicate settlement. A finalized contract hash may not be
 * settled twice (selfHealingContract.boundaries.forbidDuplicateSettlement).
 */
function createFinalityLedger() {
  const finalized = new Set();
  return {
    isFinalized: (contractHash) => finalized.has(contractHash),
    markFinalized: (contractHash) => {
      if (finalized.has(contractHash)) {
        throw new Error(`duplicate settlement blocked for contract ${contractHash}`);
      }
      finalized.add(contractHash);
      return contractHash;
    },
    size: () => finalized.size,
  };
}

module.exports = { hashLink, evaluateFinality, createFinalityLedger, FINALITY_REQUIRES };
