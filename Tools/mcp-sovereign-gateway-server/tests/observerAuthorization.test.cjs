const { test } = require('node:test');
const assert = require('node:assert/strict');
const { randomUUID } = require('node:crypto');
const { OnBehalfOfCredential } = require('@azure/identity');
const { observerAuthorization, withPaymentAssertion } = require('../dist/paymentInitiation.js');

const target = 'https://payments.example.invalid/mcp';
const tenant = randomUUID();
const audience = randomUUID();
Object.assign(process.env, {
  ENTRA_TENANT_ID: tenant, ENTRA_CLIENT_ID: randomUUID(), PAYMENTS_MCP_CLIENT_ID: audience,
  FLEET_MCP_PAYMENTS_URL: target, AZURE_FEDERATED_TOKEN_FILE: '/unused/fixture',
});
const claims = { tid: tenant, oid: randomUUID(), scp: 'KoreNet.Read', exp: Math.floor(Date.now() / 1000) + 600 };
const caller = { authenticationMethod: 'entra-oauth', verifiedClaims: claims };
const authorize = (who = caller, url = target) =>
  withPaymentAssertion('fixture', () => observerAuthorization(who, url));

test('exchange uses only the dedicated delegated read scope', async t => {
  const exchange = t.mock.method(OnBehalfOfCredential.prototype, 'getToken', async () => ({ token: 'delegated' }));
  assert.equal(await authorize(), 'Bearer delegated');
  assert.equal(exchange.mock.callCount(), 1);
  assert.equal(exchange.mock.calls[0].arguments[0], 'api://' + audience + '/Payments.Read');
});

test('rejects missing, expired, wrong-tenant, unscoped or application credentials before exchange', async t => {
  const exchange = t.mock.method(OnBehalfOfCredential.prototype, 'getToken', async () => null);
  await assert.rejects(observerAuthorization(caller, target), /unavailable/);
  await assert.rejects(authorize({ ...caller, authenticationMethod: 'shared-bearer' }), /unavailable/);
  for (const patch of [{ tid: randomUUID() }, { exp: 1 }, { scp: 'KoreNet.Read.Other' }, { idtyp: 'app' }, { oid: '' }]) {
    await assert.rejects(authorize({ ...caller, verifiedClaims: { ...claims, ...patch } }), /unavailable/);
  }
  assert.equal(exchange.mock.callCount(), 0);
});

test('never exchanges for fallback hosts or a configured insecure destination', async t => {
  const exchange = t.mock.method(OnBehalfOfCredential.prototype, 'getToken', async () => null);
  await assert.rejects(authorize(caller, 'https://fallback.invalid/mcp'), /unavailable/);
  process.env.FLEET_MCP_PAYMENTS_URL = 'http://payments.example.invalid/mcp';
  try { await assert.rejects(authorize(caller, process.env.FLEET_MCP_PAYMENTS_URL), /unavailable/); }
  finally { process.env.FLEET_MCP_PAYMENTS_URL = target; }
  assert.equal(exchange.mock.callCount(), 0);
});

test('invalid observer bindings identify the setting without disclosing values or exchanging tokens', async t => {
  const exchange = t.mock.method(OnBehalfOfCredential.prototype, 'getToken', async () => { throw Error(); });
  for (const key of ['PAYMENTS_MCP_CLIENT_ID', 'ENTRA_CLIENT_ID']) {
    const previous = process.env[key];
    try {
      delete process.env[key];
      await assert.rejects(authorize(), new RegExp(key));
      process.env[key] = 'invalid-fixture';
      await assert.rejects(authorize(), e => e.message.includes(key) && !e.message.includes('invalid-fixture'));
    } finally { process.env[key] = previous; }
  }
  assert.equal(exchange.mock.callCount(), 0);
});
