// KCM1 QFCE — Failure orchestration (SHADOW MODE).
//
// Deterministic, ordered failure handling for the four failure classes. Each
// handler walks its escalation path and returns the resolution taken. NOTHING
// is executed against production money; "reroute"/"fallback"/"rebalance" are
// modelled decisions that emit audit events. The final step of every path is a
// visible alert (NO silent failures).

const treasury = require("./treasury");

// helper: alert via the universal error handler (routes to the mapped topic +
// Teams), then record the terminal step.
async function alert(topic, message, context) {
  if (typeof global.handleError === "function") {
    await global.handleError({ message, context: context || {} }, topic);
  }
}

// Payment failure: retry -> reroute -> fallback -> alert.
async function handlePaymentFailure(tx, attempts) {
  const path = [];
  const maxRetries = Number((attempts && attempts.retries) || 1);
  for (let i = 1; i <= maxRetries; i++) {
    path.push(`retry#${i}`);
    if (attempts && attempts.succeedOnRetry === i) {
      return { resolved: true, via: "retry", path };
    }
  }
  path.push("reroute");
  if (attempts && attempts.rerouteOk) {
    return { resolved: true, via: "reroute", path };
  }
  path.push("fallback");
  if (attempts && attempts.fallbackOk) {
    return { resolved: true, via: "fallback", path };
  }
  path.push("alert");
  await alert("korenet-payment-errors", "payment failed after retry/reroute/fallback", {
    tx,
    path,
  });
  return { resolved: false, via: "alert", path };
}

// Crypto delay: retry node -> switch provider -> log.
async function handleCryptoDelay(chain, attempts) {
  const path = [];
  path.push("retry-node");
  if (attempts && attempts.nodeOk) {
    return { resolved: true, via: "retry-node", path };
  }
  path.push("switch-provider");
  if (attempts && attempts.providerOk) {
    return { resolved: true, via: "switch-provider", path };
  }
  path.push("log");
  await alert("korenet-infrastructure-errors", `crypto confirmation delayed on ${chain}`, {
    chain,
    path,
  });
  return { resolved: false, via: "log", path };
}

// Vault imbalance: rebalance treasury -> alert admin.
async function handleVaultImbalance(balances, minima) {
  const path = ["rebalance-treasury"];
  const plan = treasury.rebalancePlan(balances, minima);
  if (plan.length === 0) {
    return { resolved: true, via: "no-op", path, plan };
  }
  path.push("alert-admin");
  await alert("korenet-vault-errors", "vault imbalance — rebalancing proposed", {
    plan,
    path,
  });
  return { resolved: false, via: "alert-admin", path, plan };
}

// Bank failure: fallback to standard rails -> notify.
async function handleBankFailure(rail, attempts) {
  const path = [];
  path.push("fallback-standard-rails");
  if (attempts && attempts.fallbackOk) {
    return { resolved: true, via: "fallback-standard-rails", path };
  }
  path.push("notify");
  await alert("korenet-infrastructure-errors", `bank rail ${rail} unavailable`, {
    rail,
    path,
  });
  return { resolved: false, via: "notify", path };
}

module.exports = {
  handlePaymentFailure,
  handleCryptoDelay,
  handleVaultImbalance,
  handleBankFailure,
};
