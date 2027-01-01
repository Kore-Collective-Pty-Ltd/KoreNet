const { test } = require('node:test');
const assert = require('node:assert/strict');
const { createHash, createHmac } = require('node:crypto');
const { peerHeaders, kalefHeaders, assertReadOnlyTool } = require('../dist/peerAuth.js');

const env = { KALEF_MCP_TOKEN: 't', KALEF_MCP_LICK_KEY_ID: 'agent:mcp-sovereign-gateway', KALEF_MCP_LICK_KEY: 'k',
  SOVEREIGN_MCP_AUTH_TOKEN: 's' };
const audit = 'http://kalef.default.svc.cluster.local:8080/mqsga/mcp';

test('kalef signature follows the server canonical message', () => {
  const body = Buffer.from('{"jsonrpc":"2.0"}');
  const h = kalefHeaders(audit, env)(body);
  const message = `${h['X-Kore-LICK-Timestamp']}.${h['X-Kore-LICK-Nonce']}.POST./mqsga/mcp.${createHash('sha256').update(body).digest('hex')}`;
  assert.equal(h['X-Kore-LICK-Signature'], createHmac('sha256', 'k').update(message).digest('hex'));
  assert.equal(h.Authorization, 'Bearer t');
});

test('peer credentials fail closed and never leave their declared hosts', () => {
  assert.throws(() => peerHeaders('kalef', 'tools/list', audit, {}), /not provisioned/);
  assert.throws(() => peerHeaders('kalef', 'tools/list', 'https://example.com/mcp', env), /not released/);
  assert.throws(() => peerHeaders('mqsga', 'tools/list', 'http://mcp-kalef.korenet.cloud/mqsga/mcp', env), /not released/);
  assert.throws(() => peerHeaders('sovereign-gateway', 'tools/list', 'https://evil.example/mcp', env), /not released/);
  assert.equal(peerHeaders('sql', 'tools/list', 'https://example.com/mcp', env), undefined);
});

test('self-discovery is list-only', () => {
  const self = 'http://mcp-sovereign-gateway.korenet-copilot.svc.cluster.local:8080/mcp';
  assert.deepEqual(peerHeaders('sovereign-gateway', 'tools/list', self, env)(Buffer.alloc(0)), { Authorization: 'Bearer s' });
  assert.throws(() => peerHeaders('sovereign-gateway', 'tools/call', self, env), /called directly/);
});

test('kalef calls are limited to declared read-only tools', () => {
  const list = { result: { tools: [{ name: 'r', annotations: { readOnlyHint: true } }, { name: 'w', annotations: { readOnlyHint: false } }] } };
  assert.doesNotThrow(() => assertReadOnlyTool(list, 'r'));
  for (const name of ['w', 'missing']) assert.throws(() => assertReadOnlyTool(list, name), /read-only/);
  assert.throws(() => assertReadOnlyTool({ error: {} }, 'r'), /read-only/);
});
