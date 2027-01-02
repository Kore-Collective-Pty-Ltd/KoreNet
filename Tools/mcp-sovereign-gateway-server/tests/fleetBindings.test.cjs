const { test } = require('node:test');
const assert = require('node:assert/strict');
const { fleetMcpUrls } = require('../dist/fleetBindings.js');
test('runbook catalogue key resolves to the declared executor Service', () => {
  assert.deepEqual(fleetMcpUrls('runbook', {}), [
    'http://mcp-runbook-executor.korenet-copilot.svc.cluster.local:8080/mcp',
    'http://mcp-runbook-executor.default.svc.cluster.local:8080/mcp']);
});
test('explicit gateway binding remains first and duplicate candidates are removed', () => {
  const url = 'http://mcp-runbook-executor.korenet-copilot.svc.cluster.local:8080/mcp';
  assert.deepEqual(fleetMcpUrls('runbook', {FLEET_MCP_RUNBOOK_URL: url + '/'}), [url,
    'http://mcp-runbook-executor.default.svc.cluster.local:8080/mcp']);
});
test('other existing service names retain their namespace candidates', () => {
  assert.equal(fleetMcpUrls('knowledge-graph', {})[0],
    'http://mcp-knowledge-graph.korenet-copilot.svc.cluster.local:8080/mcp');
});
test('short names resolve to the Service they are deployed as', () => {
  assert.equal(fleetMcpUrls('fabric', {})[0],
    'http://mcp-fabric-proxy.korenet-copilot.svc.cluster.local:8080/mcp');
  assert.equal(fleetMcpUrls('treasury', {})[0],
    'http://mcp-treasury-ops.korenet-copilot.svc.cluster.local:8080/mcp');
});
test('server names cannot inject URL syntax or another authority', () => {
  for (const name of ['runbook/../x', 'user@host', 'https://example.com', '', 'a'.repeat(61)])
    assert.throws(() => fleetMcpUrls(name, {}), /Invalid fleet MCP server name/);
});

test('bob is never a generic fleet target — dedicated mTLS executor only', () => {
  assert.throws(() => fleetMcpUrls('bob', {}), /dedicated mTLS executor/);
  assert.throws(() => fleetMcpUrls('bob', {FLEET_MCP_BOB_URL: 'http://mcp-bob:8080/mcp'}), /dedicated mTLS executor/);
});

test('payments uses the declared namespace without default fallback', () => {
  const url = 'http://mcp-payments.korenet-copilot.svc.cluster.local:8080/mcp';
  assert.deepEqual(fleetMcpUrls('payments', {}), [url]);
  assert.deepEqual(fleetMcpUrls('payments', {FLEET_MCP_PAYMENTS_URL: url + '/'}), [url]);
  assert.deepEqual(fleetMcpUrls('payments', {FLEET_MCP_PAYMENTS_URL: 'http://example.invalid/mcp/'}), ['http://example.invalid/mcp', url]);
});

// Source declaration only: this does not confer downstream authentication.
test('kalef resolves only to its declared canonical Service or explicit operator binding', () => {
  const url = 'http://kalef.default.svc.cluster.local:8080/mcp';
  assert.deepEqual(fleetMcpUrls('kalef', {}), [url]);
  assert.deepEqual(fleetMcpUrls('kalef', {FLEET_MCP_KALEF_URL: url + '/'}), [url]);
  assert.deepEqual(fleetMcpUrls('kalef', {FLEET_MCP_KALEF_URL: 'https://mcp-kalef.korenet.cloud/mcp'}), ['https://mcp-kalef.korenet.cloud/mcp']);
});

test('mqsga resolves only to its scoped audit path; K-ALEF override cannot redirect it', () => {
  const audit = 'http://kalef.default.svc.cluster.local:8080/mqsga/mcp';
  const learn = 'http://kalef.default.svc.cluster.local:8080/mcp';
  assert.deepEqual(fleetMcpUrls('mqsga', {}), [audit]);
  assert.deepEqual(fleetMcpUrls('mqsga', {FLEET_MCP_KALEF_URL: 'https://example.invalid/mcp'}), [audit]);
  assert.deepEqual(fleetMcpUrls('mqsga', {FLEET_MCP_MQSGA_URL: audit + '/'}), [audit]);
  assert.deepEqual(fleetMcpUrls('mqsga', {FLEET_MCP_MQSGA_URL: 'https://mcp-kalef.korenet.cloud/mqsga/mcp/'}), ['https://mcp-kalef.korenet.cloud/mqsga/mcp']);
  assert.deepEqual(fleetMcpUrls('kalef', {FLEET_MCP_MQSGA_URL: 'https://example.invalid/mqsga/mcp'}), [learn]);
});

test('direct OneDrive discovery preserves API routes, errors and metadata', () => {
  const { withDriveDiscovery } = require('../dist/fleetBindings.js');
  const server = 'workiq-onedrive';
  const original = { timestamp: 'sample', mcpServers: [{ server: 'fabric-proxy' }] };
  const result = withDriveDiscovery(original, server);
  assert.equal(original.mcpServers.length, 1);
  assert.equal(result.timestamp, original.timestamp);
  assert.deepEqual(result.mcpServers.map(r => r.server), ['fabric-proxy', 'sql', server]);
  assert.equal(result.mcpServers[2].transport, 'direct-session');
  assert.equal(result.mcpServers[2].declaredOnly, true);
  assert.equal(withDriveDiscovery(result, server), result);
  assert.deepEqual(withDriveDiscovery(original).mcpServers.map(r => r.server), ['fabric-proxy', 'sql']);
  for (const invalid of [null, {}, {error: 'denied', mcpServers: []}, {mcpServers:[null]}, {success:false,mcpServers:[]}])
    assert.equal(withDriveDiscovery(invalid, server), invalid);
});

test('retired Postgres is diagnostic metadata, never an active SQL fallback', () => {
  const { withDriveDiscovery } = require('../dist/fleetBindings.js');
  const original = {timestamp:'sample',mcpServers:[{server:'postgres'},{server:'payments'}]};
  const result = withDriveDiscovery(original);
  assert.deepEqual(result.mcpServers.map(r => r.server),['payments','sql']);
  assert.deepEqual(result.retiredCatalogueEntries,['postgres']);
  assert.equal(result.mcpServers[1].declaredOnly,true);
  assert.equal(result.mcpServers[1].transport,'direct-session');
  assert.match(result.mcpServers[1].description,/read-only/);
  assert.equal(original.mcpServers.length,2);
  assert.equal(withDriveDiscovery(result),result);
  const already={mcpServers:[{server:'sql',description:'API-provided'}]};
  assert.equal(withDriveDiscovery(already),already);
});


test('Benjii Prime signs only the declared canonical private MCP endpoint', () => {
  const { configuredBenjiiMcp, withBenjiiDiscovery } = require('../dist/fleetBindings.js');
  const url = 'http://benjii-prime.default.svc.cluster.local/mcp';
  assert.throws(() => fleetMcpUrls('benjii-prime', {}), /BENJII_MCP_BINDING_REQUIRED/);
  for (const invalid of ['  ', 'https://adapter.example.invalid/mcp/', url + '?x=y', url.replace('http:', 'https:')]) {
    assert.throws(() => fleetMcpUrls('benjii-prime', {FLEET_MCP_BENJII_PRIME_URL:invalid}), /BENJII_MCP_BINDING_REQUIRED/);
  }
  const env = {FLEET_MCP_BENJII_PRIME_URL:url};
  assert.equal(configuredBenjiiMcp(env),url);
  assert.deepEqual(fleetMcpUrls('benjii-prime', env), [url]);
  const raw = {mcpServers:[]};
  assert.equal(withBenjiiDiscovery(raw, {}),raw);
  const declared = withBenjiiDiscovery(raw, env);
  assert.equal(declared.mcpServers[0].server,'benjii-prime');
  assert.equal(declared.mcpServers[0].declaredOnly,true);
  assert.equal(withBenjiiDiscovery(declared,env),declared);
});
