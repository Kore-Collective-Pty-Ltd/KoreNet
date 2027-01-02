const { test } = require('node:test');
const assert = require('node:assert/strict');
const { createHash, createHmac } = require('node:crypto');
const { peerHeaders, kalefHeaders, assertReadOnlyTool, KALEF_READ_TOOLS } = require('../dist/peerAuth.js');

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

test('kalef calls are limited to allow-listed read-only tools, whatever the peer declares', () => {
  const source = require('node:fs').readFileSync(
    require('node:path').resolve(__dirname, '../../../services/kalef/mcp_tools.py'), 'utf8');
  const tiers = [...source.matchAll(/\{"name": "([a-z0-9_]+)", "tier": "(Read|WriteGated)"/g)];
  const read = tiers.filter(m => m[2] === 'Read').map(m => m[1]);
  assert.deepEqual([...KALEF_READ_TOOLS].sort(), read.sort());
  for (const name of read) assert.doesNotThrow(() => assertReadOnlyTool(name));
  for (const name of ['agent_submit_feedback', 'agent_submit_correction', 'unknown', undefined]) {
    assert.throws(() => assertReadOnlyTool(name), /read-only/);
  }
});
