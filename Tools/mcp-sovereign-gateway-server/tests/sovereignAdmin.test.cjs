const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { randomUUID } = require('node:crypto');
const {
  ADMIN_TOOLS, ADMIN_TOOL_SPECS, dispatchAdminTool,
  gatewayRegistryList, gatewayRegistryGet, gatewayRegistryValidate,
  classificationRepairPlan, classificationRepairApply, classificationInspect,
  ledgerProvisionPlan, fleetResponseReconcilePlan,
  CLASSIFICATION_STATES,
} = require('../dist/sovereignAdmin.js');
const { NodeDeskCrossingStore } = require('../dist/nodeDeskCrossingStore.js');

function storeFixture(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'admin-store-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const old = process.env.SOVEREIGN_ADMIN_STORE_DIR;
  process.env.SOVEREIGN_ADMIN_STORE_DIR = root;
  t.after(() => { if (old === undefined) delete process.env.SOVEREIGN_ADMIN_STORE_DIR; else process.env.SOVEREIGN_ADMIN_STORE_DIR = old; });
  return root;
}

const writeCaller = {
  authenticationMethod: 'entra-oauth',
  authenticatedPrincipal: 'synthetic-operator',
  verifiedClaims: {
    tid: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    oid: '11111111-1111-4111-8111-111111111111',
    azp: '22222222-2222-4222-8222-222222222222',
    scp: 'KoreNet.Read KoreNet.Write',
    exp: Math.floor(Date.now() / 1000) + 120,
  },
};
const readOnlyCaller = { ...writeCaller, verifiedClaims: { ...writeCaller.verifiedClaims, scp: 'KoreNet.Read' } };

const fakeCatalogueDeps = {
  fleetMcp: async () => ({ result: { tools: [{ name: 'a' }] } }),
  gatewayRequest: async (m, p) => {
    if (p === '/api/v1/mcp') return { mcpServers: [{ server: 'korenet' }] };
    if (p === '/api/v1/controlplane') return { controlPlanes: [{ key: 'sentinel' }] };
    return {};
  },
};

test('all 28 admin tools are declared with specs and dispatch coverage', async () => {
  assert.equal(ADMIN_TOOLS.length, 28);
  for (const name of ADMIN_TOOLS) {
    assert.ok(ADMIN_TOOL_SPECS[name], name);
    assert.ok(/^[a-z]+\.[a-z_.]+$/.test(name), name);
  }
  for (const name of Object.keys(ADMIN_TOOL_SPECS)) assert.ok(ADMIN_TOOLS.includes(name));
});

test('registry list/get/validate expose canonical declarations honestly', async () => {
  const list = gatewayRegistryList();
  assert.equal(list.expected, list.canonical.length);
  assert.ok(list.canonical.some(e => e.key === 'sovereign-gateway'));
  assert.equal(gatewayRegistryGet('ledger').entry.key, 'ledger');
  assert.throws(() => gatewayRegistryGet('invented-gateway'), /not in the canonical registry/);
  const v = gatewayRegistryValidate();
  assert.equal(v.valid, true);
  assert.equal(v.findings.length, 0);
});

test('discovery probe reports unreachable servers without fabricating health', async () => {
  const deps = { ...fakeCatalogueDeps, fleetMcp: async () => { throw new Error('connection refused'); } };
  const probe = await dispatchAdminTool('gateways.discovery.probe', { server: 'ledger' }, randomUUID(), deps);
  assert.equal(probe.results[0].status, 'UNREACHABLE');
  assert.equal(probe.authenticatedDiscovery ?? true, true); // envelope level
  assert.equal(probe.results[0].toolCount, undefined);
});

test('reconcile plan computes missing/unexpected/duplicates and persists', async (t) => {
  storeFixture(t);
  const { plan, parity, persisted } = await dispatchAdminTool('gateways.reconcile.plan', {}, randomUUID(), fakeCatalogueDeps, writeCaller);
  assert.equal(persisted, true);
  assert.ok(parity.missing.length > 0); // only 2 of 44 observed in fixture
  assert.deepEqual(parity.duplicates, []);
  assert.ok(plan.operations.some(o => o.op === 'REGISTER_MISSING' && o.server === 'ledger'));
  assert.equal(plan.state, 'PLANNED');
  // status reads back the same plan + live parity
  const status = await dispatchAdminTool('gateways.reconcile.status', { planId: plan.reference }, randomUUID(), fakeCatalogueDeps);
  assert.equal(status.plan.reference, plan.reference);
});

test('reconcile apply enforces Write scope, exact phrase and honest blocker', async (t) => {
  storeFixture(t);
  const { plan } = await dispatchAdminTool('gateways.reconcile.plan', {}, randomUUID(), fakeCatalogueDeps, writeCaller);
  // read-only caller cannot apply
  await assert.rejects(
    dispatchAdminTool('gateways.reconcile.apply', { planId: plan.reference, confirm: `CONFIRM GATEWAYS RECONCILE APPLY: ${plan.reference}` }, randomUUID(), fakeCatalogueDeps, readOnlyCaller),
    /KoreNet.Write/);
  // wrong phrase
  await assert.rejects(
    dispatchAdminTool('gateways.reconcile.apply', { planId: plan.reference, confirm: 'CONFIRM' }, randomUUID(), fakeCatalogueDeps, writeCaller),
    /Confirmation required/);
  // correct phrase, no governed channel -> BLOCKED, never fabricated DELEGATED
  delete process.env.SOVEREIGN_GATEWAY_ADMIN_URL;
  const applied = await dispatchAdminTool('gateways.reconcile.apply', { planId: plan.reference, confirm: `CONFIRM GATEWAYS RECONCILE APPLY: ${plan.reference}` }, randomUUID(), fakeCatalogueDeps, writeCaller);
  assert.equal(applied.state, 'BLOCKED');
  assert.match(applied.blocker, /NO_GOVERNED_APPLY_CHANNEL/);
  assert.equal(applied.delegated, false);
});

test('reconcile rollback requires an applied plan and its own phrase', async (t) => {
  storeFixture(t);
  const { plan } = await dispatchAdminTool('gateways.reconcile.plan', {}, randomUUID(), fakeCatalogueDeps, writeCaller);
  await assert.rejects(
    dispatchAdminTool('gateways.reconcile.rollback', { planId: plan.reference, confirm: `CONFIRM GATEWAYS RECONCILE ROLLBACK: ${plan.reference}` }, randomUUID(), fakeCatalogueDeps, writeCaller),
    /nothing applied to roll back/);
});

test('drift detect reports parity facts, not deployment health', async () => {
  const drift = await dispatchAdminTool('gateways.drift.detect', {}, randomUUID(), fakeCatalogueDeps);
  assert.equal(drift.drifted, true);
  assert.ok(drift.missing.includes('korevaults'));
  assert.equal(drift.liveCatalogueDigest.length, 64);
});

test('certification verify: registered and reachable vs unregistered', async () => {
  const ok = await dispatchAdminTool('gateways.certification.verify', { server: 'korenet' }, randomUUID(), fakeCatalogueDeps);
  assert.equal(ok.certified, true);
  const missing = await dispatchAdminTool('gateways.certification.verify', { server: 'not-a-gateway' }, randomUUID(), fakeCatalogueDeps);
  assert.equal(missing.status, 'NOT_IN_CANONICAL_REGISTRY');
});

test('classification model: all 12 states, no off-model states', () => {
  assert.equal(CLASSIFICATION_STATES.length, 12);
  for (const s of ['PLANNED', 'SHADOW', 'SIMULATION', 'PRODUCTION_EXECUTION', 'INDEPENDENTLY_VERIFIED']) {
    assert.ok(CLASSIFICATION_STATES.includes(s));
  }
});

function classificationFixture(t, observations) {
  const root = storeFixture(t);
  const dir = path.join(root, 'classification');
  fs.mkdirSync(dir);
  const store = new NodeDeskCrossingStore(dir);
  for (const obs of observations) {
    store.create(obs.reference, { reference: obs.reference, currentStates: obs.states, lineage: [] });
  }
  return store;
}

test('delivery, ack and unverified runtime references never promote a shadow to production', async t => {
  const observations = [
    { reference: 'op-shadow-live', states: ['SHADOW', 'PRODUCTION_EXECUTION'], evidence: [] },
    { reference: 'op-delivered', states: ['SHADOW', 'PRODUCTION_EXECUTION', 'DELIVERED'], evidence: [{ kind: 'delivery_receipt', ref: 'r1' }] },
    { reference: 'op-ack', states: ['SHADOW', 'PRODUCTION_EXECUTION', 'ACKNOWLEDGED'], evidence: [{ kind: 'ack', ref: 'r2' }] },
    { reference: 'op-forged-runtime', states: ['SHADOW', 'PRODUCTION_EXECUTION', 'COMPLETED'], evidence: [{ kind: 'runtime_telemetry', ref: 'unresolved' }, { kind: 'verification_receipt', ref: 'unresolved' }] },
    { reference: 'op-badverify', states: ['INDEPENDENTLY_VERIFIED'], evidence: [] },
    { reference: 'op-completion-with-delivery', states: ['DELIVERED', 'COMPLETED'], evidence: [{ kind: 'delivery_receipt', ref: 'r3' }] },
    { reference: 'op-clean', states: ['PLANNED', 'DISPATCHED'], evidence: [] },
    { reference: 'op-genuine-shadow', states: ['SHADOW'], evidence: [{ kind: 'dispatch_receipt', ref: 'r4' }] },
  ];
  const store = classificationFixture(t, observations);
  const { plan, correctionCount, skippedConsistent, canApply } = classificationRepairPlan({ observations }, writeCaller);
  assert.equal(correctionCount, 6);
  assert.equal(skippedConsistent, 2);
  assert.equal(canApply, true);
  for (const op of plan.operations) {
    assert.ok(!op.correctedStates.includes('PRODUCTION_EXECUTION'));
    assert.ok(!op.correctedStates.includes('COMPLETED'));
    assert.ok(!op.correctedStates.includes('INDEPENDENTLY_VERIFIED'));
    assert.equal(op.evidenceStatus, 'UNVERIFIED_CALLER_ASSERTIONS');
    assert.equal(op.authoritativeSourceVerified, false);
    if (op.priorStates.includes('SHADOW')) assert.ok(op.correctedStates.includes('SHADOW'));
  }
  assert.throws(() => classificationRepairApply({ planId: plan.reference, confirm: 'wrong' }, randomUUID(), writeCaller), /Confirmation required/);
  const args = { planId: plan.reference, confirm: 'CONFIRM CLASSIFICATION REPAIR APPLY: ' + plan.reference };
  const applied = classificationRepairApply(args, randomUUID(), writeCaller);
  assert.equal(applied.applied, 6);
  assert.equal(applied.authoritativeSourceApplied, false);
  assert.equal(applied.executionVerified, false);
  assert.deepEqual(store.get('op-delivered').currentStates, ['SHADOW', 'DELIVERED']);
  assert.deepEqual(store.get('op-completion-with-delivery').currentStates, ['DELIVERED']);
  assert.deepEqual(store.get('op-genuine-shadow').currentStates, ['SHADOW']);
  const inspected = classificationInspect({ reference: 'op-shadow-live' });
  assert.equal(inspected.consistency.consistent, true);
  assert.equal(inspected.authoritativeSourceVerified, false);
  assert.ok(inspected.record.lineage.some(e => e.event === 'LOCAL_CLASSIFICATION_PROJECTION_CORRECTION'));
  assert.equal(classificationInspect({}).records, observations.length);
  assert.throws(() => classificationRepairApply(args, randomUUID(), writeCaller), /not applicable/);
});

test('caller-only observations cannot create durable classification records', t => {
  const obs = { reference: 'absent', states: ['SHADOW', 'PRODUCTION_EXECUTION'], evidence: [{ kind: 'runtime_telemetry', ref: 'forged' }] };
  const store = classificationFixture(t, []);
  const { plan, canApply, requiredPhrase } = classificationRepairPlan({ observations: [obs] }, writeCaller);
  assert.equal(canApply, false);
  assert.equal(requiredPhrase, null);
  assert.throws(() => classificationRepairApply({ planId: plan.reference, confirm: 'CONFIRM CLASSIFICATION REPAIR APPLY: ' + plan.reference }, randomUUID(), writeCaller), /preimage unavailable/);
  assert.equal(store.get(obs.reference), undefined);
});

test('a changed local preimage blocks the entire classification plan before applying', t => {
  const observations = [
    { reference: 'first', states: ['SHADOW', 'PRODUCTION_EXECUTION'], evidence: [] },
    { reference: 'second', states: ['SHADOW', 'PRODUCTION_EXECUTION'], evidence: [] },
  ];
  const store = classificationFixture(t, observations);
  const { plan } = classificationRepairPlan({ observations }, writeCaller);
  store.update('second', prior => ({ ...prior, lineage: [{ event: 'concurrent_update' }] }));
  assert.throws(() => classificationRepairApply({ planId: plan.reference, confirm: 'CONFIRM CLASSIFICATION REPAIR APPLY: ' + plan.reference }, randomUUID(), writeCaller), /stale/);
  assert.deepEqual(store.get('first').currentStates, observations[0].states);
  assert.deepEqual(store.get('second').currentStates, observations[1].states);
});

test('duplicate classification references are rejected', t => {
  classificationFixture(t, []);
  const obs = { reference: 'same', states: ['SHADOW', 'PRODUCTION_EXECUTION'], evidence: [] };
  assert.throws(() => classificationRepairPlan({ observations: [obs, obs] }, writeCaller), /Duplicate/);
});

test('fleet response inspect is honest when store or feed absent', async () => {
  const r1 = await dispatchAdminTool('fleet.response.inspect', {}, randomUUID(), {});
  assert.equal(r1.storeAvailable, false);
});

test('fleet response reconciles signed recipient receipts but never redispatches', async (t) => {
  storeFixture(t);
  const mailbox = fs.mkdtempSync(path.join(os.tmpdir(), 'mbx-'));
  t.after(() => fs.rmSync(mailbox, { recursive: true, force: true }));
  const mbx = new NodeDeskCrossingStore(mailbox);
  const { upsertAgentMailMessage } = require('../dist/agentMailbox.js');
  const { generateKeyPairSync, sign } = require('node:crypto');
  const sender = 'chatgpt-sovereign-connector';
  const { record: delivered } = upsertAgentMailMessage(mbx, {
    dedupKey: 'a', direction: 'outbound', kind: 'agent-message', to: 'bob',
    from: sender, correlationId: randomUUID(), body: 'm1', feedHttpStatus: 200,
  });
  const { record: failed } = upsertAgentMailMessage(mbx, {
    dedupKey: 'b', direction: 'outbound', kind: 'agent-message', to: 'benjii',
    from: sender, correlationId: randomUUID(), body: 'm2', feedHttpStatus: 500,
  });
  const pair = generateKeyPairSync('ed25519');
  const foreign = generateKeyPairSync('ed25519');
  const previous = process.env.AGENT_MAIL_RECEIPT_KEYS;
  t.after(() => {
    if (previous === undefined) delete process.env.AGENT_MAIL_RECEIPT_KEYS;
    else process.env.AGENT_MAIL_RECEIPT_KEYS = previous;
  });
  process.env.AGENT_MAIL_RECEIPT_KEYS = JSON.stringify([
    { agent: delivered.to, kid: 'test', publicKey: pair.publicKey.export({ type: 'spki', format: 'pem' }) },
    { agent: failed.to, kid: 'test', publicKey: pair.publicKey.export({ type: 'spki', format: 'pem' }) },
  ]);
  function receipt(record, key) {
    const encode = value => Buffer.from(JSON.stringify(value)).toString('base64url');
    const header = encode({ alg: 'EdDSA', typ: 'agent-ack+jwt', kid: 'test' });
    const claims = encode({ iss: record.to, aud: record.from, sub: record.messageId,
      correlationId: record.correlationId, event: 'agent-mail.committed',
      jti: randomUUID(), iat: Math.floor(Date.now() / 1000) });
    const input = header + '.' + claims;
    return { value: { kind: 'agent-message', to: record.from, inReplyTo: record.correlationId,
      message: 'agent-ack:' + record.messageId + ':' + input + '.' + sign(null, Buffer.from(input), key).toString('base64url') } };
  }
  const posts = [];
  const deps = { agentMailboxStore: mbx, agentMailPost: async (...args) => {
    posts.push(args);
    throw new Error('Unexpected redispatch');
  } };
  const { plan, candidateCount, unackedStillWaiting, canApply, requiredPhrase } = fleetResponseReconcilePlan(deps, writeCaller);
  assert.equal(candidateCount, 2);
  assert.equal(unackedStillWaiting, 1);
  assert.equal(canApply, false);
  assert.equal(requiredPhrase, null);
  assert.deepEqual(new Set(plan.operations.map(o => o.messageId)), new Set([delivered.messageId, failed.messageId]));
  assert.ok(plan.operations.every(o => o.op === 'RECONCILE_SIGNED_RECEIPT_ONLY'));
  const args = { planId: plan.reference, confirm: 'CONFIRM FLEET RESPONSE APPLY: ' + plan.reference };
  const apply = (overrides, caller = writeCaller) =>
    dispatchAdminTool('fleet.response.reconcile.apply', overrides, randomUUID(), deps, caller);
  await assert.rejects(apply(args, readOnlyCaller), /KoreNet.Write/);
  await assert.rejects(apply({ ...args, confirm: 'wrong' }), /Confirmation required/);
  await assert.rejects(apply(args), /Authenticated recipient receipt channel unavailable/);

  const reads = [];
  // A matching routing hint and wrong-key signature must not establish ACKED.
  deps.agentMailFeed = async (_corrId, filter) => {
    reads.push(filter);
    return filter === delivered.correlationId ? [receipt(delivered, foreign.privateKey)] : [];
  };
  const blocked = await apply(args);
  assert.equal(blocked.state, 'BLOCKED');
  assert.equal(blocked.redispatched, false);
  assert.equal(blocked.executionVerified, false);
  assert.equal(blocked.results.length, 2);
  assert.ok(blocked.results.every(r => r.action === 'RECEIPT_NOT_VERIFIED' &&
    !r.recipientAcknowledged && !r.redispatched && !r.executionVerified));
  assert.equal(mbx.get(delivered.messageId).state, 'DELIVERED');
  assert.equal(mbx.get(failed.messageId).state, 'FAILED');
  assert.deepEqual(new Set(reads), new Set([delivered.correlationId, failed.correlationId]));
  assert.equal(posts.length, 0);
  await assert.rejects(apply(args), /not applicable/);

  // A fresh, correlation-filtered plan may verify a real signed receipt.
  // It must not replay the original dispatch or assert execution.
  deps.agentMailFeed = async (_corrId, filter) => {
    assert.equal(filter, delivered.correlationId);
    return [receipt(delivered, pair.privateKey)];
  };
  const fresh = fleetResponseReconcilePlan(deps, writeCaller, delivered.correlationId);
  assert.equal(fresh.candidateCount, 1);
  assert.equal(fresh.canApply, true);
  const verified = await apply({ planId: fresh.plan.reference, confirm: fresh.requiredPhrase });
  assert.equal(verified.state, 'APPLY_APPROVED');
  assert.equal(verified.results[0].action, 'AUTHENTICATED_RECEIPT_VERIFIED');
  assert.equal(verified.results[0].recipientAcknowledged, true);
  assert.equal(verified.executionVerified, false);
  assert.equal(verified.redispatched, false);
  assert.equal(mbx.get(delivered.messageId).state, 'ACKED');
  assert.equal(mbx.get(failed.messageId).state, 'FAILED');
  assert.equal(posts.length, 0);
  assert.equal(fleetResponseReconcilePlan(deps, writeCaller, delivered.correlationId).candidateCount, 0);
});

test('ledger provision rejects financial artifacts at plan time', async (t) => {
  storeFixture(t);
  for (const bad of ['financial_balance', 'ledger_posting', 'new_authoritative_ledger', 'postgresql_dependency', 'external_bank_recognition']) {
    await assert.rejects(
      dispatchAdminTool('ledger.provision.plan', {
        namespace: 'tenant-a',
        steps: [{ artifact: 'tenant_namespace', name: 'n', target: `create ${bad}` }],
      }, randomUUID(), {}, writeCaller),
      /forbidden artifact/);
  }
  const { plan } = await dispatchAdminTool('ledger.provision.plan', {
    namespace: 'tenant-a',
    steps: [{ artifact: 'tenant_namespace', name: 'ns-a', target: 'aks/korenet-ledger' },
      { artifact: 'truth_mesh', name: 'tm', target: 'ledger-truth-mesh' }],
  }, randomUUID(), {}, writeCaller);
  assert.equal(plan.state, 'PLANNED');
  // apply without channel -> honest BLOCKED, requires exact phrase
  const applied = await dispatchAdminTool('ledger.provision.apply',
    { planId: plan.reference, confirm: `CONFIRM LEDGER PROVISION APPLY: ${plan.reference}` }, randomUUID(), {}, writeCaller);
  assert.equal(applied.state, 'BLOCKED');
  // verify is honest: not delegated -> NOT_VERIFIED
  const v = await dispatchAdminTool('ledger.provision.verify', { planId: plan.reference }, randomUUID(), {});
  assert.equal(v.verified, false);
});

test('admin execution plan requires registered typed operations and returns the approval package', async (t) => {
  storeFixture(t);
  const { plan, requiredApproval } = await dispatchAdminTool('admin.execution.plan',
    { operationType: 'ARGO_RECONCILIATION_SUSPEND', parameters: { action: 'SUSPEND' } }, randomUUID(), {}, writeCaller);
  assert.equal(requiredApproval.confirmationPhrase, 'CONFIRM RUNBOOK EXECUTION: RB-ARGO-RECONCILIATION-CONTROL-001');
  assert.equal(requiredApproval.parametersSha256.length, 64);
  await assert.rejects(
    dispatchAdminTool('admin.execution.plan', { operationType: 'UNRESTRICTED_SHELL' }, randomUUID(), {}, writeCaller));
  // apply without the full signed envelope fails closed
  await assert.rejects(
    dispatchAdminTool('admin.execution.apply', { execution: {} }, randomUUID(), {}, writeCaller));
});

test('mutations reject shared-bearer identity (no delegated scope)', async (t) => {
  storeFixture(t);
  const shared = { authenticationMethod: 'shared-bearer', authenticatedPrincipal: 'chatgpt-plugin' };
  const { plan } = await dispatchAdminTool('gateways.reconcile.plan', {}, randomUUID(), fakeCatalogueDeps, shared);
  await assert.rejects(
    dispatchAdminTool('gateways.reconcile.apply', { planId: plan.reference, confirm: `CONFIRM GATEWAYS RECONCILE APPLY: ${plan.reference}` }, randomUUID(), fakeCatalogueDeps, shared),
    /KoreNet.Write/);
});

test('unknown admin tool names fail closed', async () => {
  await assert.rejects(dispatchAdminTool('gateways.invented', {}, randomUUID(), {}), /Unknown admin tool/);
});

function delegationFixture(t) {
  storeFixture(t);
  const keys = ['SOVEREIGN_GATEWAY_ADMIN_URL', 'KORENET_LEDGER_PROVISION_URL', 'SOVEREIGN_GATEWAY_ADMIN_TOKEN'];
  const saved = Object.fromEntries(keys.map(k => [k, process.env[k]]));
  const originalFetch = global.fetch;
  t.after(() => {
    global.fetch = originalFetch;
    for (const k of keys) {
      if (saved[k] === undefined) delete process.env[k];
      else process.env[k] = saved[k];
    }
  });
  process.env.SOVEREIGN_GATEWAY_ADMIN_URL = 'https://admin.example.invalid';
  process.env.KORENET_LEDGER_PROVISION_URL = 'https://ledger.example.invalid';
  delete process.env.SOVEREIGN_GATEWAY_ADMIN_TOKEN;
}

async function delegationCases() {
  const gw = await dispatchAdminTool('gateways.reconcile.plan', {}, randomUUID(), fakeCatalogueDeps, writeCaller);
  const ledger = await dispatchAdminTool('ledger.provision.plan', {
    namespace: 'tenant-a',
    steps: [{ artifact: 'tenant_namespace', name: 'ns-a', target: 'aks/korenet-ledger' }],
  }, randomUUID(), fakeCatalogueDeps, writeCaller);
  return [
    { tool: 'gateways.reconcile.apply', planId: gw.plan.reference, confirm: 'CONFIRM GATEWAYS RECONCILE APPLY: ' + gw.plan.reference },
    { tool: 'ledger.provision.apply', planId: ledger.plan.reference, confirm: 'CONFIRM LEDGER PROVISION APPLY: ' + ledger.plan.reference },
  ];
}

test('admin delegation denies missing credentials and never replays blocked plans', async t => {
  delegationFixture(t);
  let requests = 0;
  global.fetch = async () => { requests++; throw new Error('Unexpected request'); };
  for (const { tool, ...args } of await delegationCases()) {
    const result = await dispatchAdminTool(tool, args, randomUUID(), fakeCatalogueDeps, writeCaller);
    assert.equal(result.delegated, false);
    assert.equal(result.state, 'BLOCKED');
    assert.match(result.blocker, /NO_GOVERNED/);
    await assert.rejects(dispatchAdminTool(tool, args, randomUUID(), fakeCatalogueDeps, writeCaller), /reconciliation/);
  }
  assert.equal(requests, 0);
});

test('admin delegation rejects plaintext or credential-bearing destination URLs', async t => {
  delegationFixture(t);
  process.env.SOVEREIGN_GATEWAY_ADMIN_TOKEN = 'synthetic-test-binding';
  process.env.SOVEREIGN_GATEWAY_ADMIN_URL = 'http://admin.example.invalid';
  process.env.KORENET_LEDGER_PROVISION_URL = 'https://user@ledger.example.invalid';
  let requests = 0;
  global.fetch = async () => { requests++; throw new Error('Unexpected request'); };
  for (const { tool, ...args } of await delegationCases()) {
    const result = await dispatchAdminTool(tool, args, randomUUID(), fakeCatalogueDeps, writeCaller);
    assert.equal(result.state, 'BLOCKED');
    assert.equal(result.delegated, false);
  }
  assert.equal(requests, 0);
});

test('uncertain admin submissions are reserved, authenticated, redirect-disabled and not replayable', async t => {
  delegationFixture(t);
  process.env.SOVEREIGN_GATEWAY_ADMIN_TOKEN = 'synthetic-test-binding';
  const requests = [];
  global.fetch = async (url, options) => {
    requests.push({ url, options });
    throw new Error('Simulated timeout after submission');
  };
  for (const { tool, ...args } of await delegationCases()) {
    const result = await dispatchAdminTool(tool, args, randomUUID(), fakeCatalogueDeps, writeCaller);
    assert.equal(result.state, 'BLOCKED');
    assert.equal(result.blocker, 'DELEGATION_OUTCOME_UNCERTAIN_RECONCILIATION_REQUIRED');
    await assert.rejects(dispatchAdminTool(tool, args, randomUUID(), fakeCatalogueDeps, writeCaller), /reconciliation/);
  }
  assert.equal(requests.length, 2);
  for (const {url, options} of requests) {
    assert.match(url, /^https:\/\//);
    assert.equal(options.redirect, 'error');
    assert.equal(options.headers.Authorization, 'Bearer synthetic-test-binding');
    assert.equal(options.method, 'POST');
  }
});

test('admin delegation receipt is not proof of provisioned artifacts', async t => {
  delegationFixture(t);
  process.env.SOVEREIGN_GATEWAY_ADMIN_TOKEN = 'synthetic-test-binding';
  global.fetch = async () => ({ ok: true, status: 202, text: async () => 'accepted' });
  const [, { tool, ...args }] = await delegationCases();
  const result = await dispatchAdminTool(tool, args, randomUUID(), fakeCatalogueDeps, writeCaller);
  assert.equal(result.state, 'DELEGATED');
  assert.equal(result.delegated, true);
  const verify = await dispatchAdminTool('ledger.provision.verify', {planId: args.planId}, randomUUID(), {});
  assert.equal(verify.verified, false);
  assert.equal(verify.delegationReceiptRecorded, true);
  await assert.rejects(dispatchAdminTool(tool, args, randomUUID(), fakeCatalogueDeps, writeCaller), /reconciliation/);
});
