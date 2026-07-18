// KCM1 QFCE — local launch entrypoint (SHADOW MODE).
//
// Boots the shadow-mode go-live orchestrator: proves every KCM1 subsystem
// invariant (vault segregation, liquidity routing, crypto/card/banking/
// compliance rules) and emits an audit trail. This process performs NO
// financial execution. Production go-live (real money movement) runs only via
// POST /api/korenet/orchestrator/kcm1-go-live behind the PNR preflight gate.
//
// eventbus MUST be required first — it installs global.sendToEventBus /
// notifyTeams / handleError used by every runbook.
require("./eventbus");
const startSystem = require("./orchestrator");

(async () => {
  console.log("Starting KCM1 (shadow-mode launch orchestrator)...");
  try {
    const result = await startSystem();
    console.log("KCM1 launch result:", JSON.stringify(result));
  } catch (err) {
    // Fail-closed: a failed launch exits non-zero so CI/operators see it.
    process.exitCode = 1;
  }
})();
