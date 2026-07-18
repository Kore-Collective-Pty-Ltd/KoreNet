// KCM1 QFCE — Master go-live orchestrator (SHADOW MODE).
//
// Runs the ten activation runbooks in a fixed, safe order and returns a
// GO / NO-GO result. This local orchestrator performs NO financial execution —
// it proves every subsystem invariant holds and emits an audit trail. The
// governed PRODUCTION go-live (real money movement) runs only via
// POST /api/korenet/orchestrator/kcm1-go-live behind the fail-closed PNR
// preflight gate. On any failure the error is routed to its mapped topic and a
// Teams alert is raised (NO_SILENT_FAILURES), then the failure is re-thrown.

const runbooks = require("./runbooks");

// Fixed activation order. EventBus enforcement runs early so error routing is
// guaranteed for everything after it; compliance gates before "live"; monitoring
// is last so it observes the fully-activated stack.
const SEQUENCE = [
  "SECURITY_INITIALIZATION",
  "INFRASTRUCTURE_PRECHECK",
  "EVENTBUS_ENFORCEMENT",
  "VAULT_SYSTEM_ACTIVATION",
  "TREASURY_LIQUIDITY_ENGINE",
  "CRYPTO_ENGINE_ACTIVATION",
  "CARD_SYSTEM_ACTIVATION",
  "BANKING_RAILS_ACTIVATION",
  "COMPLIANCE_ENGINE",
  "MONITORING_SYSTEM",
];

async function startSystem() {
  const completed = [];
  try {
    for (const key of SEQUENCE) {
      const runbook = runbooks[key];
      if (typeof runbook !== "function") {
        throw new Error(`runbook not found or not callable: ${key}`);
      }
      await runbook();
      completed.push(key);
    }

    await sendToEventBus("korenet-infrastructure-events", {
      type: "KCM1_LIVE",
      status: "SUCCESS",
      sequence: completed,
      timestamp: new Date().toISOString(),
    });
    notifyTeams("🚀 KCM1 LIVE", "All systems operational");
    console.log("\n🚀 KCM1 FULLY LIVE ✅");
    return { status: "LIVE", completed };
  } catch (err) {
    // NO_SILENT_FAILURES: route to the mapped topic + Teams, then re-throw.
    await handleError(
      { message: err.message, context: { completed } },
      "korenet-infrastructure-errors"
    );
    notifyTeams("❌ GO LIVE FAILED", err.message);
    console.error("❌ FAILURE:", err.message);
    throw err;
  }
}

module.exports = startSystem;
module.exports.SEQUENCE = SEQUENCE;
