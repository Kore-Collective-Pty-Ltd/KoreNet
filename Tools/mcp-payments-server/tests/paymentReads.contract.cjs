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
    return Response.json(data, { status });
  };
  const result = await client.callTool({ name: 'payments_' + name, arguments: { ...args, correlationId } });
  assert.deepEqual(requests, [['https://fixture.invalid' + path, 'GET', correlationId]]);
  return { failed: Boolean(result.isError), body: JSON.parse(result.content[0].text) };
}

test('payment status uses the versioned controller and escapes the key', async () => {
  const data = { success: true, paymentId: 'abc/123', status: 'PENDING' };
  const result = await call('getPaymentStatus', { paymentId: data.paymentId }, '/api/v1/payment/status/abc%2F123', data);
  assert.deepEqual(result, { failed: false, body: data });
});

test('authorization failure cannot fall back to a different route', async () => {
  const result = await call('getPaymentStatus', { paymentId: koreId }, '/api/v1/payment/status/' + koreId, {}, 403);
  assert.ok(result.failed);
  assert.match(result.body.message, /403/);
});

test('UETR search retains its existing contract', async () => {
  const result = await call('getPaymentStatus', { uetr: koreId }, '/api/payments/search/uetr/' + koreId, { found: false });
  assert.equal(result.body.found, false);
});

test('GL posting is not bank posting and controller defaults are not evidence', async () => {
  const data = { success: true, found: true, koreId, paymentId: rowId, rail: 'SWIFT',
    isFrozen: false, currentState: 'SETTLED', visibilityState: 'POSTED', glPosted: true,
    receiverInstitution: '', uetr: null };
  const { body } = await call('getPostSettlementStatus', { koreId }, '/api/payments/' + koreId + '/status', data);
  assert.equal(body.paymentId, rowId);
  assert.equal(body.glPosted, true);
  assert.equal(body.visibilityState, 'INTERNAL_GL_POSTED');
  assert.equal(body.bankCredit, 'UNVERIFIED');
  assert.equal(body.rail, null);
  assert.equal(body.isFrozen, null);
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
  const data = { success: true, koreId, paymentId: rowId, bankAcks: [{ id: 'example' }], settlements: [], visibilities: [] };
  const result = await call('getPostSettlementEvidence', { koreId }, '/api/payments/' + koreId + '/evidences', data);
  assert.deepEqual(result, { failed: false, body: data });
});

test('execution status cannot be attributed to another payment', async () => {
  const data = { success: true, paymentId: rowId, status: 'SETTLED' };
  const result = await call('getPaymentStatus', { paymentId: koreId }, '/api/v1/payment/status/' + koreId, data);
  assert.equal(result.failed, true);
});

test('empty placeholders are not evidence', async () => {
  const data = { success: true, koreId, paymentId: rowId, bankAcks: [null, {}], settlements: [], visibilities: [] };
  const result = await call('getPostSettlementEvidence', { koreId }, '/api/payments/' + koreId + '/evidences', data);
  assert.equal(result.failed, true);
});
