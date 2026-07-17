'use strict';

const { MANIFEST } = require('../core/manifest');

/**
 * NCD / ISO 20022 validator (PACS family).
 *
 * Validates that an outbound payment context satisfies the manifest ncd
 * controls: ISO validation required, bank ISO profile match, liquidity-capable
 * route, and a structurally valid PACS message. Invalid PACS blocks the route
 * (ncd.blockOnInvalidPACS).
 */
const NCD = MANIFEST.ncd;

const SUPPORTED_PACS = Object.freeze(['pacs.008', 'pacs.009', 'pacs.002', 'pacs.004']);

function validateBic(bic) {
  // ISO 9362: 8 or 11 chars, A-Z0-9.
  return typeof bic === 'string' && /^[A-Z0-9]{8}([A-Z0-9]{3})?$/.test(bic);
}

function validatePacsType(msgType) {
  return SUPPORTED_PACS.includes(msgType);
}

/**
 * Returns { valid, reasons[] }. Never throws — callers route failures through
 * the eventbus and dashboard.
 */
function validate(context) {
  const reasons = [];

  if (NCD.requireISOValidation && !context.isoMessage) {
    reasons.push('ISO_MESSAGE_MISSING');
  }
  if (context.isoMessage && !validatePacsType(context.isoMessage.type)) {
    reasons.push('UNSUPPORTED_PACS_TYPE');
  }
  if (context.isoMessage && !validateBic(context.isoMessage.creditorBic)) {
    reasons.push('INVALID_CREDITOR_BIC');
  }
  if (NCD.requireBankIsoProfileMatch && context.bankIsoProfile !== context.isoMessage?.type) {
    reasons.push('BANK_ISO_PROFILE_MISMATCH');
  }
  if (NCD.requireLiquidityCapableRoute && context.liquidityCapable !== true) {
    reasons.push('ROUTE_NOT_LIQUIDITY_CAPABLE');
  }

  const valid = reasons.length === 0;
  return { valid, reasons, blocked: !valid && NCD.blockOnInvalidPACS };
}

module.exports = { validate, validateBic, validatePacsType, SUPPORTED_PACS };
