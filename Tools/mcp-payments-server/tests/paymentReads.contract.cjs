// Run npm run build, then node --test tests/paymentReads.contract.cjs
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const { Client } = require('@modelcontextprotocol/sdk/client/index.js');
const { InMemoryTransport } = require('@modelcontextprotocol/sdk/inMemory.js');
process.env.KORENET_API_BASE_URL = 'https://fixture.invalid';
process.env.KORENET_API_BEARER = 'test-only';
delete process.env.SERVICE_BUS_NAMESPACE_FQDN;
const { createMcpServer } = require('../dist/index.js');
const client = new Client({ name: 'read-contract', version: '1' });
const koreId = '12345678-0000-4000-a000-000000000001';
const rowId = '12345678-0000-4000-a000-000000000002';
const correlationId = '12345678-0000-4000-a000-000000000003';
const originalFetch = global.fetch;
let server;

before(async () => {
  server = createMcpServer();
  const [reader, writer] = InMemoryTransport.createLinkedPair();
  await Promise.all([server.connect(writer), client.connect(reader)]);
});
after(async () => {
  global.fetch = originalFetch;
  await client.close();
  await server?.close();
});

async function call(name, args, path, data, status = 200) {
  const requests = [];
  global.fetch = async (url, options) => {
    requests.push([url, options.method, options.headers['x-correlation-id']]);
    if (url.endsWith('/read-access')) return Response.json({ success: true, allowed: true, koreId, paymentId: rowId });
    return Response.json(data, { status });
  };
  const result = await client.callTool({ name: 'payments_' + name, arguments: { ...args, correlationId } });
  assert.deepEqual(requests, [
    ['https://fixture.invalid/api/payments/' + koreId + '/read-access', 'GET', correlationId],
    ['https://fixture.invalid' + path, 'GET', correlationId],
  ]);
  return { failed: Boolean(result.isError), body: JSON.parse(result.content[0].text) };
}

test('payment status uses the versioned controller for a bound settlement', async () => {
  const data = { success: true, paymentId: koreId, status: 'SETTLED' };
  const result = await call('getPaymentStatus', { paymentId: data.paymentId }, '/api/v1/payment/status/' + koreId, data);
  assert.deepEqual(result, { failed: false, body: data });
});

test('authorization failure cannot fall back to a different route', async () => {
  const result = await call('getPaymentStatus', { paymentId: koreId }, '/api/v1/payment/status/' + koreId, {}, 403);
  assert.ok(result.failed);
  assert.match(result.body.message, /403/);
});

test('UETR search retains its existing contract', async () => {
  const match = { success: true, found: true, paymentId: rowId, uetr: koreId, paymentStatus: { currentState: 'PENDING' } };
  const result = await call('getPaymentStatus', { uetr: koreId }, '/api/payments/search/uetr/' + koreId, match);
  assert.deepEqual(result, { failed: false, body: match });
});

test('GL posting is not bank posting and controller defaults are not evidence', async () => {
  const data = { success: true, found: true, koreId, paymentId: rowId, rail: 'SWIFT',
    isFrozen: false, settled: true, currentState: 'SETTLED', visibilityState: 'POSTED', glPosted: true,
    receiverInstitution: '', uetr: null };
  const { body } = await call('getPostSettlementStatus', { koreId }, '/api/payments/' + koreId + '/status', data);
  assert.equal(body.paymentId, rowId);
  assert.equal(body.glPosted, true);
  assert.equal(body.visibilityState, 'INTERNAL_GL_POSTED');
  assert.equal(body.bankCredit, 'UNVERIFIED');
  assert.equal(body.rail, null);
  assert.equal(body.isFrozen, null);
  assert.equal(body.settled, null);
});

test('unknown status stays unknown', async () => {
  const data = { success: true, found: false, koreId };
  const { body } = await call('getPostSettlementStatus', { koreId }, '/api/payments/' + koreId + '/status', data);
  assert.deepEqual(body, data);
});

for (const [tool, suffix, payload] of [
  ['getPostSettlementHistory', 'history', { transitions: [] }],
  ['getPostSettlementEvidence', 'evidences', { bankAcks: [], settlements: [], visibilities: [] }],
]) {
  test(tool + ' cannot report a placeholder ID as a payment match', async () => {
    const data = { success: true, paymentId: rowId, ...payload };
    const { body, failed } = await call(tool, { koreId }, '/api/payments/' + koreId + '/' + suffix, data);
    assert.equal(failed, true);
    assert.equal(body.success, false);
    assert.equal(body.correlationId, correlationId);
    assert.equal(JSON.stringify(body).includes(rowId), false);
  });
}

test('the controller must bind records to the requested ID', async () => {
  const data = { success: true, found: true, koreId: rowId, paymentId: rowId, glPosted: true };
  const { failed } = await call('getPostSettlementStatus', { koreId }, '/api/payments/' + koreId + '/status', data);
  assert.equal(failed, true);
});

test('empty history with an echoed lookup key is still unverified', async () => {
  const data = { success: true, koreId, paymentId: rowId, transitions: [] };
  const { failed } = await call('getPostSettlementHistory', { koreId }, '/api/payments/' + koreId + '/history', data);
  assert.ok(failed);
});

test('bound evidence containing a record passes through unchanged', async () => {
  const data = { success: true, koreId, paymentId: rowId, bankCredit: 'UNVERIFIED', bankAcks: [{ id: correlationId, bankRole: 'RECEIVER', ackStatus: 'PENDING', ackAt: '2026-01-01T10:00:00Z' }], settlements: [], visibilities: [] };
  const result = await call('getPostSettlementEvidence', { koreId }, '/api/payments/' + koreId + '/evidences', data);
  assert.deepEqual(result, { failed: false, body: data });
});

test('execution status cannot be attributed to another payment', async () => {
  const data = { success: true, paymentId: rowId, status: 'SETTLED' };
  const result = await call('getPaymentStatus', { paymentId: koreId }, '/api/v1/payment/status/' + koreId, data);
  assert.equal(result.failed, true);
  assert.match(result.body.message, /not bound to the requested identifier/);
});

test('empty placeholders are not evidence', async () => {
  const data = { success: true, koreId, paymentId: rowId, bankAcks: [null, {}], settlements: [], visibilities: [] };
  const result = await call('getPostSettlementEvidence', { koreId }, '/api/payments/' + koreId + '/evidences', data);
  assert.equal(result.failed, true);
});

test('rejects plausible placeholders and mixed invalid records', async () => {
  for (const invalid of [{ id: rowId }, { note: 'ok' }, { id: rowId, ackAt: 'no', ackStatus: 'OK', bankRole: 'RECEIVER' }]) {
    const data = { success: true, koreId, paymentId: rowId, bankAcks: [invalid], settlements: [],
      visibilities: [{ id: correlationId, lastCheckedAt: '2026-01-01T00:00:00Z', isCustomerVisible: false, availableBalanceIndicated: false }] };
    const { failed } = await call('getPostSettlementEvidence', { koreId }, '/api/payments/' + koreId + '/evidences', data);
    assert.ok(failed);
  }
});

test('scope denial or scope mismatch never reaches the status handler', async () => {
  for (const response of [Response.json({}, { status: 403 }),
    Response.json({ success: true, allowed: true, koreId: rowId, paymentId: rowId })]) {
    const urls = [];
    global.fetch = async url => { urls.push(url); return response; };
    const result = await client.callTool({ name: 'payments_getPaymentStatus', arguments: { paymentId: koreId } });
    assert.equal(result.isError, true);
    assert.deepEqual(urls, ['https://fixture.invalid/api/payments/' + koreId + '/read-access']);
  }
});

test('HTTP without delegated context cannot fall back to the installed bearer', async () => {
  const before = process.env.MCP_HTTP_ENABLED;
  process.env.MCP_HTTP_ENABLED = 'true';
  let count = 0;
  global.fetch = async () => { count++; return Response.json({}); };
  try {
    const result = await client.callTool({ name: 'payments_getPaymentStatus', arguments: { paymentId: koreId } });
    assert.equal(result.isError, true);
    assert.equal(count, 0);
  } finally {
    if (before == null) delete process.env.MCP_HTTP_ENABLED; else process.env.MCP_HTTP_ENABLED = before;
  }
});

test('UETR lookup rejects row substitution after a successful entitlement check', async () => {
  const response = { success: true, found: true, paymentId: correlationId, uetr: koreId };
  const result = await call('searchByUetr', { uetr: koreId }, '/api/payments/search/uetr/' + koreId, response);
  assert.ok(result.failed);
});

test('missing or malformed observer credentials fail before a token exchange', async () => {
  const { authenticateObserver, observerReady } = require('../dist/observerIdentity.js');
  const bindings = {
    ENTRA_TENANT_ID: koreId, PAYMENTS_MCP_CLIENT_ID: rowId, PAYMENTS_GATEWAY_CLIENT_ID: correlationId,
    AZURE_FEDERATED_TOKEN_FILE: '/unused/fixture', PAYMENTS_API_READ_SCOPE: 'api://fixture.invalid/transfers.read',
  };
  const prior = Object.fromEntries(Object.keys(bindings).map(k => [k, process.env[k]]));
  try {
    Object.assign(process.env, bindings);
    assert.ok(observerReady());
    await assert.rejects(authenticateObserver(), /Authentication required/);
    await assert.rejects(authenticateObserver('Bearer invalid'));
    process.env.PAYMENTS_API_READ_SCOPE = 'api://fixture.invalid/transfers.write';
    assert.equal(observerReady(), false);
  } finally {
    for (const [key, old] of Object.entries(prior)) {
      if (old == null) delete process.env[key]; else process.env[key] = old;
    }
  }
});
