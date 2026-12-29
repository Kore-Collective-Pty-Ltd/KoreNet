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
    ['https://fixture.invalid/api/v1/payment/observer/' + koreId + '/read-access', 'GET', correlationId],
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
  const result = await call('getPaymentStatus', { uetr: koreId }, '/api/v1/payment/observer/search/uetr/' + koreId, match);
  assert.deepEqual(result, { failed: false, body: match });
});

test('GL posting is not bank posting and controller defaults are not evidence', async () => {
  const data = { success: true, found: true, koreId, paymentId: rowId, rail: 'SWIFT',
    isFrozen: false, settled: true, currentState: 'SETTLED', visibilityState: 'POSTED', glPosted: true,
    receiverInstitution: '', uetr: null };
  const { body } = await call('getPostSettlementStatus', { koreId }, '/api/v1/payment/observer/' + koreId + '/status', data);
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
  const { body } = await call('getPostSettlementStatus', { koreId }, '/api/v1/payment/observer/' + koreId + '/status', data);
  assert.deepEqual(body, data);
});

for (const [tool, suffix, payload] of [
  ['getPostSettlementHistory', 'history', { transitions: [] }],
  ['getPostSettlementEvidence', 'evidences', { bankAcks: [], settlements: [], visibilities: [] }],
]) {
  test(tool + ' cannot report a placeholder ID as a payment match', async () => {
    const data = { success: true, paymentId: rowId, ...payload };
    const { body, failed } = await call(tool, { koreId }, '/api/v1/payment/observer/' + koreId + '/' + suffix, data);
    assert.equal(failed, true);
    assert.equal(body.success, false);
    assert.equal(body.correlationId, correlationId);
    assert.equal(JSON.stringify(body).includes(rowId), false);
  });
}

test('the controller must bind records to the requested ID', async () => {
  const data = { success: true, found: true, koreId: rowId, paymentId: rowId, glPosted: true };
  const { failed } = await call('getPostSettlementStatus', { koreId }, '/api/v1/payment/observer/' + koreId + '/status', data);
  assert.equal(failed, true);
});

test('empty history with an echoed lookup key is still unverified', async () => {
  const data = { success: true, koreId, paymentId: rowId, transitions: [] };
  const { failed } = await call('getPostSettlementHistory', { koreId }, '/api/v1/payment/observer/' + koreId + '/history', data);
  assert.ok(failed);
});

test('bound evidence keeps explicit operation provenance', async () => {
  const data = { success: true, koreId, paymentId: rowId, bankCredit: 'UNVERIFIED', operationId: null, operationIdSource: 'UNVERIFIED', bankAcks: [{ id: correlationId, bankRole: 'RECEIVER', ackStatus: 'PENDING', ackAt: '2026-01-01T10:00:00Z' }], settlements: [], visibilities: [] };
  const result = await call('getPostSettlementEvidence', { koreId }, '/api/v1/payment/observer/' + koreId + '/evidences', data);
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
  const result = await call('getPostSettlementEvidence', { koreId }, '/api/v1/payment/observer/' + koreId + '/evidences', data);
  assert.equal(result.failed, true);
});

test('rejects plausible placeholders and mixed invalid records', async () => {
  for (const invalid of [{ id: rowId }, { note: 'ok' }, { id: rowId, ackAt: 'no', ackStatus: 'OK', bankRole: 'RECEIVER' }]) {
    const data = { success: true, koreId, paymentId: rowId, bankAcks: [invalid], settlements: [],
      visibilities: [{ id: correlationId, lastCheckedAt: '2026-01-01T00:00:00Z', isCustomerVisible: false, availableBalanceIndicated: false }] };
    const { failed } = await call('getPostSettlementEvidence', { koreId }, '/api/v1/payment/observer/' + koreId + '/evidences', data);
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
    assert.deepEqual(urls, ['https://fixture.invalid/api/v1/payment/observer/' + koreId + '/read-access']);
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
  const result = await call('searchByUetr', { uetr: koreId }, '/api/v1/payment/observer/search/uetr/' + koreId, response);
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

test('explicit receiver and reference are kept separate from an untyped bank', async () => {
  const input = { success: true, found: true, glPosted: true, koreId, paymentId: rowId,
    receiverInstitution: 'Fixture Receiver', uetr: correlationId };
  const path = '/api/v1/payment/observer/' + koreId + '/status';
  const unknown = await call('getPostSettlementStatus', { koreId }, path, input);
  assert.equal(unknown.body.receiverInstitution, null);
  assert.equal(unknown.body.uetr, null);
  const bound = await call('getPostSettlementStatus', { koreId }, path, {
    ...input, receiverInstitutionSource: 'PAYMENT_RECEIVER', uetrSource: 'LINKED_SETTLEMENT',
  });
  assert.equal(bound.body.receiverInstitution, input.receiverInstitution);
  assert.equal(bound.body.uetr, correlationId);
  assert.equal(bound.body.bankCredit, 'UNVERIFIED');
});

test('execution rejects a different settlement row behind the same payment ID', async () => {
  const result = await call('getPaymentStatus', { paymentId: koreId }, '/api/v1/payment/status/' + koreId,
    { success: true, paymentId: koreId, settlementRowId: correlationId, status: 'PENDING' });
  assert.ok(result.failed);
});

test('two replicas serve one stateless initialization and call with isolated identities', async () => {
  const express = require('express');
  const { once } = require('node:events');
  const { observer } = require('../dist/observerIdentity.js');
  const { handleMcpHttpRequest } = require('../dist/index.js');
  const replicas = [];
  const seen = [];
  const send = (port, method, params, identity = 'one', headers = {}) => originalFetch(
    'http://127.0.0.1:' + port + '/mcp', {
      method: 'POST', headers: { 'content-type': 'application/json',
        accept: 'application/json, text/event-stream', 'x-fixture': identity, ...headers },
      body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }),
    });
  global.fetch = async (url, opts) => {
    seen.push(opts.headers.Authorization);
    return Response.json(url.endsWith('/read-access')
      ? { success: true, allowed: true, koreId, paymentId: rowId }
      : { success: true, paymentId: koreId, settlementRowId: rowId, status: 'PENDING' });
  };
  try {
    for (let i = 0; i < 2; i++) {
      const app = express();
      app.use(express.json());
      app.post('/mcp', (req, res) => {
        const principal = req.header('x-fixture');
        if (!principal) return handleMcpHttpRequest(req, res);
        return observer.run({ principal, apiToken: async () => principal }, () => handleMcpHttpRequest(req, res));
      });
      const replica = app.listen(0, '127.0.0.1');
      replicas.push(replica);
      await once(replica, 'listening');
    }
    const [a, b] = replicas.map(r => r.address().port);
    const init = await send(a, 'initialize', { protocolVersion: '2024-11-05', capabilities: {},
      clientInfo: { name: 'fixture', version: '1' } });
    assert.equal(init.status, 200);
    assert.equal(init.headers.get('mcp-session-id'), null);
    assert.ok((await init.json()).result);
    const params = { name: 'payments_getPaymentStatus', arguments: { paymentId: koreId } };
    const result = await send(b, 'tools/call', params);
    assert.equal(result.status, 200);
    assert.equal(JSON.parse((await result.json()).result.content[0].text).paymentId, koreId);
    assert.equal((await send(a, 'tools/call', params, 'two')).status, 200);
    assert.equal((await send(a, 'tools/call', params, '')).status, 401);
    assert.equal((await send(b, 'tools/call', params, 'one', { 'mcp-session-id': 'old' })).status, 409);
    assert.deepEqual(seen, ['Bearer one', 'Bearer one', 'Bearer two', 'Bearer two']);
  } finally {
    global.fetch = originalFetch;
    for (const r of replicas) { r.closeAllConnections(); r.close(); }
  }
});

test('keep the Operations ID even with a UETR, without ever populating the wire field', async () => {
  const operationId = 'ASTL-202610162319350000-1234abcd';
  const data = { success: true, found: true, glPosted: true, koreId, paymentId: rowId,
    operationId, operationIdSource: 'LINKED_ATOMIC_SETTLEMENT', rail: 'DLT',
    uetr: null, uetrSource: 'UNRECORDED' };
  const status = async changes => (await call('getPostSettlementStatus', { koreId },
    '/api/v1/payment/observer/' + koreId + '/status', { ...data, ...changes })).body;
  const internal = await status({});
  assert.equal(internal.uetr, null);
  assert.deepEqual(internal.displayReference, { label: 'Operations ID', value: operationId });
  for (const rail of ['SWIFT', 'UNKNOWN', null, 'DLT']) {
    const withUetr = await status({ rail, uetr: correlationId, uetrSource: 'PAYMENT' });
    assert.equal(withUetr.operationId, operationId);
    assert.deepEqual(withUetr.displayReference, { label: 'UETR', value: correlationId });
    if (rail !== 'DLT') {
      const missing = await status({ rail });
      assert.equal(missing.operationId, operationId);
      assert.deepEqual(missing.displayReference, { label: 'UETR', value: null });
    }
  }
  for (const changes of [{ operationIdSource: null }, { operationId: koreId }, { runId: operationId },
    { trackingId: operationId }, { operationId: operationId + '-run' }]) {
    const result = await status(changes);
    assert.equal(result.operationId, null);
    assert.equal(result.displayReference.value, null);
  }
});

async function runtime(component, endpoint, path, body, status = 200) {
  const requests = [];
  global.fetch = async (url, opts) => {
    requests.push([url, opts.method, opts.headers['x-correlation-id']]);
    return Response.json(body, { status });
  };
  const result = await client.callTool({
    name: 'payments_getRuntimeEndpoint', arguments: { component, endpoint, correlationId },
  });
  assert.deepEqual(requests, [['https://fixture.invalid' + path, 'GET', correlationId]]);
  return { failed: Boolean(result.isError), body: JSON.parse(result.content[0].text) };
}

test('each payment probe has a distinct case-insensitive route and a bound component', async () => {
  const routes = new Set();
  for (const [component, prefix, service] of [
    ['payments', '/api/v1/payment/probes/payments/', 'Payments'],
    ['postSettlement', '/api/v1/payment/probes/post-settlement/', 'PostSettlement'],
    ['paymentExecution', '/api/v1/payment/', 'PaymentExecution'],
  ]) {
    for (const endpoint of ['health', 'readiness', 'metrics']) {
      const data = endpoint === 'metrics' ? { service, healthy: true }
        : { service, success: true, ready: endpoint === 'readiness', status: endpoint === 'health' ? 'healthy' : 'ready' };
      const path = prefix + endpoint;
      routes.add(path.toLowerCase());
      assert.deepEqual(await runtime(component, endpoint, path, data), { failed: false, body: data });
    }
  }
  assert.equal(routes.size, 9);
});

test('generic, mismatched, failed and not-ready probes never count as recovery', async () => {
  const path = '/api/v1/payment/probes/post-settlement/readiness';
  const valid = { service: 'PostSettlement', success: true, ready: true, status: 'ready' };
  for (const body of [{}, 'OK', { ...valid, service: 'Payments' }, { ...valid, ready: false },
    { ...valid, success: false }, { ...valid, status: 'unavailable' }]) {
    assert.ok((await runtime('postSettlement', 'readiness', path, body)).failed);
  }
  for (const status of [401, 403, 404, 500, 503]) {
    const result = await runtime('postSettlement', 'readiness', path, valid, status);
    assert.ok(result.failed);
    assert.ok(result.body.message.includes(String(status)));
  }
});

test('aggregate payment metrics use the same service and health checks as direct metrics', async () => {
  for (const [payload, expectedFailure] of [
    ['fallback page', true], [{}, true], [{ service: 'PostSettlement', healthy: true }, true],
    [{ service: 'Payments', healthy: false }, true], [{ service: 'Payments', healthy: true }, false],
  ]) {
    const urls = [];
    global.fetch = async (url, opts) => {
      urls.push(url);
      assert.equal(opts.method, 'GET');
      assert.equal(opts.headers['x-correlation-id'], correlationId);
      if (url.endsWith('/db-status-audit')) return Response.json({ counts: {} });
      return typeof payload === 'string' ? new Response(payload) : Response.json(payload);
    };
    const result = await client.callTool({
      name: 'payments_getPaymentMetrics', arguments: { includePortfolio: false, correlationId },
    });
    assert.deepEqual(urls.sort(), ['https://fixture.invalid/api/v1/payment-recovery/db-status-audit',
      'https://fixture.invalid/api/v1/payment/probes/payments/metrics']);
    assert.equal(Boolean(result.isError), expectedFailure);
    if (!expectedFailure) assert.deepEqual(JSON.parse(result.content[0].text).serviceMetrics, payload);
  }
});

test('global recovery observer uses the scoped Fabric route and cannot retry or fall back', async () => {
  const payload = {success:true, source:'FABRIC_AZURE_SQL_SCOPED', coverage:'BOUNDED_REGISTERED_SCOPE',
    stuckPayments:[{id:rowId,paymentId:koreId,uetr:null,status:'PENDING',amount:'17.123',
      currency:'EUR',glPosted:false,createdAt:'2026-01-01T10:00:00Z',stuckMinutes:60,
      bankCredit:'UNVERIFIED',canRetry:false}],returnedCount:1,limit:20,olderThanMinutes:1,
    statusFilter:null,retrievedAt:'2026-01-01T11:00:00Z'};
  for (const [tool, args] of [['getPendingPayments',{olderThanMinutes:1,limit:20}],['getPaymentHistory',{limit:20}]]) {
    for (const [body, status, fails] of [[payload,200,false],[{},401,true],[{},403,true],[{},500,true],
      [{...payload,coverage:'ALL'},200,true],[{...payload,returnedCount:2},200,true],
      [{...payload,stuckPayments:[{...payload.stuckPayments[0],canRetry:true}]},200,true]]) {
      const urls = [];
      global.fetch = async (url, opts) => {
        urls.push(url);
        assert.equal(opts.method,'GET');
        assert.equal(opts.headers['x-correlation-id'],correlationId);
        return Response.json(body,{status});
      };
      const result = await client.callTool({name:'payments_'+tool,arguments:{...args,correlationId}});
      assert.equal(Boolean(result.isError),fails);
      assert.deepEqual(urls,['https://fixture.invalid/api/v1/payment/observer/recovery/pending?olderThanMinutes=1&limit=20']);
      if (!fails) assert.deepEqual(JSON.parse(result.content[0].text),payload);
    }
  }
});
