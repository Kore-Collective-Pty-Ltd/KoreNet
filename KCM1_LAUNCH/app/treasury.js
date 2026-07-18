// KCM1 QFCE — Treasury & liquidity engine (SHADOW MODE).
//
// Deterministic liquidity routing + rebalancing decisions. NO value moves here:
// every function returns a DECISION/PLAN that the governed, PNR-gated execution
// path would act on. Fail-closed on unknown modes.
//
// Routing doctrine:
//   userMode "SPEED"  -> M3 (instant liquidity pool)
//   userMode "STABLE" -> M1M2 (user settled funds)
//   otherwise         -> AI-optimized by amount (large loads draw M4 credit)

const LARGE_LOAD_THRESHOLD = 250000; // >= this uses M4 credit lines

function aiOptimizedDecision(tx) {
  const amount = Number((tx && tx.amount) || 0);
  if (!Number.isFinite(amount) || amount < 0) {
    throw new Error(`invalid tx amount for liquidity decision: ${tx && tx.amount}`);
  }
  if (amount >= LARGE_LOAD_THRESHOLD) {
    return { rail: "M4", reason: "large load -> M4 credit line" };
  }
  if (amount > 0) {
    return { rail: "M3", reason: "instant op -> M3 liquidity pool" };
  }
  return { rail: "M1M2", reason: "default -> user settled funds" };
}

function liquidityDecision(tx, userMode) {
  if (userMode === "SPEED") {
    return { rail: "M3", reason: "speed mode -> instant liquidity" };
  }
  if (userMode === "STABLE") {
    return { rail: "M1M2", reason: "stable mode -> user settled funds" };
  }
  if (userMode && userMode !== "AI") {
    // Fail-closed: an unrecognized explicit mode is refused rather than guessed.
    throw new Error(`unknown liquidity userMode: ${userMode}`);
  }
  return aiOptimizedDecision(tx);
}

// Threshold monitoring: given pool balances + minima, produce a concrete
// rebalancing plan (moves are proposals, never executed here).
function rebalancePlan(balances, minima) {
  const plan = [];
  for (const [pool, min] of Object.entries(minima)) {
    const bal = Number(balances[pool] || 0);
    if (bal < min) {
      plan.push({
        pool,
        shortfall: min - bal,
        action: "PROPOSE_TOPUP_FROM_PREFUND",
      });
    }
  }
  return plan;
}

module.exports = {
  LARGE_LOAD_THRESHOLD,
  liquidityDecision,
  aiOptimizedDecision,
  rebalancePlan,
};
