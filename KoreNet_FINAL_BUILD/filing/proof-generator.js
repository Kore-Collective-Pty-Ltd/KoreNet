'use strict';

const crypto = require('crypto');

/**
 * Proof generator.
 *
 * Produces a tamper-evident settlement proof binding the transaction's
 * finality conditions, hash chain and timestamps. requireProofGeneration is a
 * master control: no transaction reaches final_event_emitted without a proof.
 */
function generateProof(state) {
  const payload = {
    correlationId: state.correlationId,
    selectedBank: state.selectedBank || null,
    bic: state.bic || null,
    isoStatus: state.isoStatus || null,
    bankStatus: state.bankStatus || null,
    contractStatus: state.contractStatus || null,
    hashLink: state.hashLink || null,
    legalFinality: Boolean(state.legalFinality),
    settlementStatus: state.settlementStatus || null,
    generatedAt: new Date().toISOString(),
  };

  const proofHash = crypto.createHash('sha256').update(JSON.stringify(payload)).digest('hex');

  return {
    proofId: crypto.randomUUID(),
    proofHash,
    payload,
    valid: Boolean(
      payload.legalFinality &&
        payload.hashLink &&
        payload.bankStatus === 'accepted' &&
        payload.contractStatus === 'confirmed',
    ),
  };
}

function verifyProof(proof) {
  if (!proof || !proof.payload || !proof.proofHash) return false;
  const recomputed = crypto.createHash('sha256').update(JSON.stringify(proof.payload)).digest('hex');
  return recomputed === proof.proofHash;
}

module.exports = { generateProof, verifyProof };
