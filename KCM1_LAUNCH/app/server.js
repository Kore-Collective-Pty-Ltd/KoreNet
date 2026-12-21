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
const express = require("express");
const startSystem = require("./orchestrator");

function createRuntime(orchestrate = startSystem) {
  const app = express();
  const state = { status: "initializing", result: null, error: null };

  app.get("/health", (_req, res) => {
    if (state.status !== "healthy") {
      return res.status(503).json({ status: state.status });
    }
    return res.json({ status: "healthy", orchestrationComplete: true });
  });

  const orchestration = Promise.resolve()
    .then(() => orchestrate())
    .then((result) => {
      state.status = "healthy";
      state.result = result;
      console.log("KCM1 launch result:", JSON.stringify(result));
      return result;
    })
    .catch((error) => {
      state.status = "unhealthy";
      state.error = error;
      console.error("KCM1 shadow orchestration failed:", error.message);
    });

  return { app, state, orchestration };
}

function startServer() {
  console.log("Starting KCM1 (shadow-mode launch orchestrator)...");
  const runtime = createRuntime();
  const port = Number(process.env.PORT || 3000);
  const server = runtime.app.listen(port, () => {
    console.log(`KCM1 health server listening on port ${port}`);
  });
  process.on("SIGTERM", () => server.close());
  return { ...runtime, server };
}

if (require.main === module) {
  startServer();
}

module.exports = { createRuntime, startServer };
