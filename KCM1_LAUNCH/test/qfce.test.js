// KCM1 QFCE — smoke + invariant tests (Node built-in test runner).
//   node --test        (from KCM1_LAUNCH/)
//   npm test
//
// eventbus MUST be required first — it installs the globals every module uses.
require("../app/eventbus");

const { test } = require("node:test");
const assert = require("node:assert");

const vaults = require("../app/vaults");
const treasury = require("../app/treasury");
const failure = require("../app/failure");
const runbooks = require("../app/runbooks");
const startSystem = require("../app/orchestrator");
const { createRuntime } = require("../app/server");

async function health(app) {
  const server = app.listen(0);
  try {
    const { port } = server.address();
    return await fetch(`http://127.0.0.1:${port}/health`);
  } finally {
    server.close();
  }
}

test("health stays fail-closed until shadow orchestration succeeds", async () => {
  let complete;
  const runtime = createRuntime(
    () => new Promise((resolve) => { complete = resolve; })
  );

  assert.strictEqual((await health(runtime.app)).status, 503);
  complete({ status: "LIVE" });
  await runtime.orchestration;
  assert.strictEqual((await health(runtime.app)).status, 200);
});

test("health remains unavailable after shadow orchestration failure", async () => {
  const runtime = createRuntime(async () => { throw new Error("shadow failed"); });
  await runtime.orchestration;

  const response = await health(runtime.app);
  assert.strictEqual(response.status, 503);
  assert.deepStrictEqual(await response.json(), { status: "unhealthy" });
});

test("orchestrator brings all 10 runbooks live in QFCE order", async () => {
  const result = await startSystem();
  assert.strictEqual(result.status, "LIVE");
  assert.strictEqual(result.completed.length, 10);
  assert.deepStrictEqual(result.completed, startSystem.SEQUENCE);
  // a KCM1_LIVE success event was emitted to the infra topic
  const live = global.__KCM1_EVENTS.find(
    (e) => e.data && e.data.type === "KCM1_LIVE" && e.data.status === "SUCCESS"
  );
  assert.ok(live, "expected a KCM1_LIVE SUCCESS event");
});

test("eventbus registers korenet-vault-errors and refuses unknown topics", async () => {
  assert.ok(global.__KCM1_TOPICS.includes("korenet-vault-errors"));
  await assert.rejects(
    () => global.sendToEventBus("korenet-not-a-topic", {}),
    /unregistered EventBus topic/
  );
});

test("vault segregation: USER vs TREASURY partition is enforced", () => {
  const good = {
    M1: { name: "M1", klass: vaults.USER },
    M3: { name: "M3", klass: vaults.TREASURY },
  };
  const summary = vaults.validateSegregation(good);
  assert.deepStrictEqual(summary.userVaults, ["M1"]);
  assert.deepStrictEqual(summary.treasuryVaults, ["M3"]);

  const bad = { X: { name: "X", klass: "MYSTERY" } };
  assert.throws(() => vaults.validateSegregation(bad), vaults.SegregationError);

  const onlyUser = { M1: { name: "M1", klass: vaults.USER } };
  assert.throws(() => vaults.validateSegregation(onlyUser), vaults.SegregationError);
});

test("vault transfer path: cross-class refused except via SETTLEMENT bridge", () => {
  const vs = {
    M1: { name: "M1", klass: vaults.USER, bridge: false },
    M2: { name: "M2", klass: vaults.USER, bridge: false },
    M3: { name: "M3", klass: vaults.TREASURY, bridge: false },
    SETTLEMENT: { name: "SETTLEMENT", klass: vaults.TREASURY, bridge: true },
  };
  assert.ok(vaults.assertTransferPath(vs, "M1", "M2")); // same class
  assert.ok(vaults.assertTransferPath(vs, "M1", "SETTLEMENT")); // via bridge
  assert.throws(
    () => vaults.assertTransferPath(vs, "M1", "M3"),
    vaults.SegregationError
  );
});

test("treasury liquidity routing is deterministic + fail-closed", () => {
  assert.strictEqual(treasury.liquidityDecision({ amount: 100 }, "SPEED").rail, "M3");
  assert.strictEqual(treasury.liquidityDecision({ amount: 100 }, "STABLE").rail, "M1M2");
  assert.strictEqual(treasury.liquidityDecision({ amount: 500000 }, "AI").rail, "M4");
  assert.strictEqual(treasury.liquidityDecision({ amount: 50 }, "AI").rail, "M3");
  assert.throws(() => treasury.liquidityDecision({ amount: 1 }, "NONSENSE"));
});

test("treasury rebalance plan proposes top-ups below minima", () => {
  const plan = treasury.rebalancePlan({ M3: 10, M4: 100 }, { M3: 50, M4: 50 });
  assert.strictEqual(plan.length, 1);
  assert.strictEqual(plan[0].pool, "M3");
  assert.strictEqual(plan[0].shortfall, 40);
});

test("failure orchestration walks retry -> reroute -> fallback -> alert", async () => {
  const alerted = await failure.handlePaymentFailure({ id: "t1" }, {});
  assert.strictEqual(alerted.resolved, false);
  assert.deepStrictEqual(alerted.path, ["retry#1", "reroute", "fallback", "alert"]);

  const retried = await failure.handlePaymentFailure(
    { id: "t2" },
    { retries: 2, succeedOnRetry: 1 }
  );
  assert.strictEqual(retried.resolved, true);
  assert.strictEqual(retried.via, "retry");
});

test("vault imbalance triggers rebalance + admin alert on korenet-vault-errors", async () => {
  const before = global.__KCM1_EVENTS.filter(
    (e) => e.topic === "korenet-vault-errors"
  ).length;
  const res = await failure.handleVaultImbalance({ M3: 5 }, { M3: 100 });
  assert.strictEqual(res.resolved, false);
  assert.strictEqual(res.plan.length, 1);
  const after = global.__KCM1_EVENTS.filter(
    (e) => e.topic === "korenet-vault-errors"
  ).length;
  assert.strictEqual(after, before + 1);
});

test("bank failure falls back then notifies", async () => {
  const ok = await failure.handleBankFailure("Interac", { fallbackOk: true });
  assert.strictEqual(ok.resolved, true);
  const bad = await failure.handleBankFailure("SEPA", {});
  assert.strictEqual(bad.resolved, false);
  assert.deepStrictEqual(bad.path, ["fallback-standard-rails", "notify"]);
});

test("rule guards: crypto->card, direct-crypto card funding, and name-mismatch are refused", () => {
  assert.ok(runbooks.assertCryptoRoute("wallet"));
  assert.throws(() => runbooks.assertCryptoRoute("card"));
  assert.ok(runbooks.assertCardFundingPath("wallet"));
  assert.throws(() => runbooks.assertCardFundingPath("crypto"));
  assert.ok(runbooks.assertBankWithdrawal("A", "A", true));
  assert.throws(() => runbooks.assertBankWithdrawal("A", "B", true)); // name mismatch
  assert.throws(() => runbooks.assertBankWithdrawal("A", "A", false)); // unverified
});
