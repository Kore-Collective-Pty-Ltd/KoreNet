const { test } = require('node:test');
const assert = require('node:assert/strict');
const { randomUUID } = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { initiatePayment, withPaymentAssertion } = require('../dist/paymentInitiation.js');

function fixture(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'initiation-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const tenantId = randomUUID(), objectId = randomUUID();
  const file = path.join(root, 'mandates');
  Object.assign(process.env, { PAYMENT_JOURNAL_DIR: root, PAYMENT_MANDATES_FILE: file,
    PAYMENT_APPROVAL_ORIGIN: 'https://approval.invalid', ENTRA_TENANT_ID: tenantId });
  const future = new Date(Date.now() + 60000).toISOString();
  const binding = { mandateId: 'test', tenantId, objectId, enabled: true, expiresAt: future,
    debtorAccountId: 'private-source', creditorAccountId: 'private-destination', consentId: 'private-consent',
    currency: 'ZAR', maxAmount: '500.00', routes: ['KORENET_API_V13','OPEN_BANKING_QUANTUM'] };
  fs.writeFileSync(file, JSON.stringify([binding]));
  const caller = { authenticationMethod: 'entra-oauth', verifiedClaims: { tid: tenantId, oid: objectId,
    exp: Math.floor(Date.now()/1000) + 60, scp: 'KoreNet.Read KoreNet.Write' } };
  const args = { mandateId: 'test', amount: '14.10', currency: 'ZAR', reference: 'example',
    route: 'KORENET_API_V13', settlement: 'T+0', idempotencyKey: randomUUID() };
  const receipt = { success: true, status: 'Pending', paymentId: 'ID-' + '1'.repeat(32),
    requestId: randomUUID(), requiredApprovalCount: 2, requiredApprovers: ['private-approver'], expiresAt: future };
  const requests = [];
  const exchange = async (tenant, token) => {
    assert.equal(tenant, tenantId);
    assert.equal(token, 'inbound');
    return 'delegated';
  };
  const post = async (url, init) => {
    requests.push({ url, ...init });
    return Response.json(receipt);
  };
  const run = (patch = {}, send = post, getToken = exchange) => withPaymentAssertion('inbound', () =>
    initiatePayment({ ...args, ...patch }, caller, randomUUID(), getToken, send));
  return { run, binding, file, caller, requests, receipt, args };
}

test('only the delegated approval endpoint receives the server-bound account pair and exact amount', async t => {
  const { run, requests, receipt } = fixture(t);
  const result = await run();
  assert.equal(result.requestId, receipt.requestId);
  assert.equal(result.dispatched, false);
  assert.doesNotMatch(JSON.stringify(result), /private-|delegated|inbound/);
  const [request] = requests;
  assert.equal(request.url, 'https://approval.invalid/api/Approval/delegated-initiation');
  assert.equal(request.headers.Authorization, 'Bearer delegated');
  assert.equal(request.redirect, 'error');
  const body = JSON.parse(request.body);
  assert.equal(body.amount, 14.10);
  assert.ok(request.body.endsWith('"amount":14.10}'));
  assert.equal(body.debtorAccountId, 'private-source');
  assert.equal(body.creditorAccountId, 'private-destination');
  assert.equal(JSON.parse(body.remittanceInformation).requestedRoute, 'KORENET_API_V13');
  assert.equal((await run()).replayed, true);
  await assert.rejects(run({ amount: '14.11' }), /CONFLICT/);
  await assert.rejects(run({ route: 'OPEN_BANKING_QUANTUM' }), /CONFLICT/);
  assert.equal(requests.length, 1);
  await run({ route: 'OPEN_BANKING_QUANTUM', idempotencyKey: randomUUID() });
  assert.equal(requests.length, 2);
  assert.notEqual(requests[0].headers['Idempotency-Key'], requests[1].headers['Idempotency-Key']);
});

test('no shared, missing, cross-tenant, future, expired or read-only identity', async t => {
  const { run, caller, args, requests } = fixture(t);
  await assert.rejects(initiatePayment(args, caller, randomUUID()), /DELEGATED_WRITE_REQUIRED/);
  const claims = caller.verifiedClaims;
  for (const patch of [{ tid: randomUUID() }, { exp: 1 }, { nbf: 9999999999 }, { idtyp: 'app' },
    { scp: 'KoreNet.WriteExtra' }, { scp: 'KoreNet.Read' }]) {
    caller.verifiedClaims = { ...claims, ...patch };
    await assert.rejects(run(), /DELEGATED_WRITE_REQUIRED/);
  }
  caller.verifiedClaims = claims;
  caller.authenticationMethod = 'shared-bearer';
  await assert.rejects(run(), /DELEGATED_WRITE_REQUIRED/);
  assert.equal(requests.length, 0);
});

test('fails closed on invalid, unbound and excessive requests', async t => {
  const { run, binding, file, requests } = fixture(t);
  for (const patch of [{ amount: 1 }, { amount: '1e3' }, { amount: '0.00' }, { amount: '0.001' },
    { creditorAccountId: 'injected' }, { currency: 'USD' }, { route: 'OTHER' }, { approved: true },
    { amount: '500.01' }, { mandateId: 'other' }]) await assert.rejects(run(patch), /PAYMENT_/);
  for (const change of [{ enabled: false }, { expiresAt: new Date(0).toISOString() }, { objectId: randomUUID() },
    { routes: ['OPEN_BANKING_QUANTUM'] }]) {
    fs.writeFileSync(file, JSON.stringify([{ ...binding, ...change }]));
    await assert.rejects(run(), /MANDATE/);
  }
  assert.equal(requests.length, 0);
});

test('no fallback after token exchange failure or untrusted transport', async t => {
  const { run, requests } = fixture(t);
  await assert.rejects(run({}, undefined, async () => { throw Error('private'); }), /^Error: PAYMENT_DELEGATION_UNAVAILABLE$/);
  process.env.PAYMENT_APPROVAL_ORIGIN = 'http://insecure.invalid';
  await assert.rejects(run(), /CONFIGURATION_REQUIRED/);
  assert.equal(requests.length, 0);
});

test('post timeout, malformed success and unexpected execution never auto-retry', async t => {
  const { run, receipt, requests } = fixture(t);
  for (const send of [async () => { throw Error('private timeout'); }, async () => Response.json({}),
    async () => Response.json({ ...receipt, status: 'Executed' }), async () => new Response('', { status: 500 })]) {
    const key = { idempotencyKey: randomUUID() };
    await assert.rejects(run(key, send), /^Error: PAYMENT_RECONCILE_BEFORE_RETRY$/);
    await assert.rejects(run(key), /RECONCILE_BEFORE_RETRY/);
  }
  assert.equal(requests.length, 0);
});

test('concurrent attempts across store instances create at most one request', async t => {
  const { run, requests } = fixture(t);
  const outcomes = await Promise.allSettled(Array.from({ length: 10 }, () => run()));
  assert.equal(requests.length, 1);
  assert.ok(outcomes.some(r => r.status === 'fulfilled' && !r.value.replayed));
});

test('revocation during delegated exchange prevents the POST', async t => {
  const { run, requests, file } = fixture(t);
  await assert.rejects(run({}, undefined, async () => {
    fs.writeFileSync(file, '[]');
    return 'delegated';
  }), /MANDATE_UNAVAILABLE/);
  assert.equal(requests.length, 0);
});

test('historical receipt remains caller-bound after mandate removal', async t => {
  const { run, caller, requests, file } = fixture(t);
  const prior = await run();
  fs.writeFileSync(file, '[]');
  assert.equal((await run()).requestId, prior.requestId);
  caller.verifiedClaims.oid = randomUUID();
  await assert.rejects(run(), /MANDATE_UNAVAILABLE/);
  assert.equal(requests.length, 1);
});

test('large approved decimal stays exact on the wire', async t => {
  const { run, binding, file, requests } = fixture(t);
  const amount = '999999999999999.99';
  fs.writeFileSync(file, JSON.stringify([{ ...binding, maxAmount: amount }]));
  await run({ amount });
  assert.ok(requests[0].body.endsWith('"amount":999999999999999.99}'));
});
