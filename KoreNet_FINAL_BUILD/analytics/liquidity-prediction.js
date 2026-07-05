'use strict';

const crypto = require('crypto');

/**
 * Liquidity prediction engine.
 *
 * Produces a deterministic, explainable liquidity probability for a candidate
 * settlement route. This is a heuristic model — it does not move funds. The
 * orchestrator uses the probability to gate routing (requireLiquidityValidation).
 */
const DEFAULT_THRESHOLD = 0.75;

function clamp01(n) {
  if (Number.isNaN(n)) return 0;
  return Math.min(1, Math.max(0, n));
}

/**
 * Deterministic score derived from route attributes so repeated predictions
 * for the same inputs are stable and auditable.
 */
function predict(route) {
  const corridor = route.corridor || 'UNKNOWN';
  const amount = Number(route.amount) || 0;
  const bankScore = clamp01((route.bankReliability ?? 0.9));
  const headroom = Number(route.liquidityHeadroom);

  // Headroom ratio: how much of available liquidity this payment consumes.
  let headroomFactor = 1;
  if (Number.isFinite(headroom) && headroom > 0) {
    headroomFactor = clamp01(1 - amount / headroom);
  }

  // Stable corridor jitter for explainability without randomness at runtime.
  const seed = crypto.createHash('sha256').update(`${corridor}:${route.bic || ''}`).digest();
  const corridorBias = (seed[0] / 255) * 0.1; // 0..0.1

  const probability = clamp01(0.5 * bankScore + 0.4 * headroomFactor + corridorBias);

  return {
    corridor,
    bic: route.bic || null,
    probability: Number(probability.toFixed(4)),
    factors: {
      bankScore: Number(bankScore.toFixed(4)),
      headroomFactor: Number(headroomFactor.toFixed(4)),
      corridorBias: Number(corridorBias.toFixed(4)),
    },
  };
}

function isLiquidityCapable(prediction, threshold = DEFAULT_THRESHOLD) {
  return prediction.probability >= threshold;
}

module.exports = { predict, isLiquidityCapable, DEFAULT_THRESHOLD };
