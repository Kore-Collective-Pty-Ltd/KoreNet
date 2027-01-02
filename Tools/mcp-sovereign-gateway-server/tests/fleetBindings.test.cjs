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
  assert.deepEqual(result.mcpServers.map(r => r.server), ['fabric-proxy', 'sql', server, 'azure-ai-foundry']);
  assert.equal(result.mcpServers[2].transport, 'direct-session');
  assert.equal(result.mcpServers[2].declaredOnly, true);
  assert.equal(withDriveDiscovery(result, server), result);
  assert.deepEqual(withDriveDiscovery(original).mcpServers.map(r => r.server), ['fabric-proxy', 'sql', 'azure-ai-foundry']);
  for (const invalid of [null, {}, {error: 'denied', mcpServers: []}, {mcpServers:[null]}, {success:false,mcpServers:[]}])
    assert.equal(withDriveDiscovery(invalid, server), invalid);
});

test('retired Postgres is diagnostic metadata, never an active SQL fallback', () => {
  const { withDriveDiscovery } = require('../dist/fleetBindings.js');
  const original = {timestamp:'sample',mcpServers:[{server:'postgres'},{server:'payments'}]};
  const result = withDriveDiscovery(original);
  assert.deepEqual(result.mcpServers.map(r => r.server),['payments','sql','azure-ai-foundry']);
  assert.deepEqual(result.retiredCatalogueEntries,['postgres']);
  assert.equal(result.mcpServers[1].declaredOnly,true);
  assert.equal(result.mcpServers[1].transport,'direct-session');
  assert.match(result.mcpServers[1].description,/read-only/);
  assert.equal(original.mcpServers.length,2);
  assert.equal(withDriveDiscovery(result),result);
  const already={mcpServers:[{server:'sql',description:'API-provided'},{server:'azure-ai-foundry',description:'API-provided'}]};
  assert.equal(withDriveDiscovery(already),already);
});

test('Foundry aliases resolve to the existing toolkit service', () => {
  const expected = fleetMcpUrls('foundry-toolkit', {});
  assert.equal(expected[0], 'http://mcp-foundry-toolkit.korenet-copilot.svc.cluster.local:8080/mcp');
  for (const alias of ['foundry', 'azure-ai-foundry']) assert.deepEqual(fleetMcpUrls(alias, {}), expected);
});

test('Foundry discovery is declared only and idempotent', () => {
  const { withDriveDiscovery } = require('../dist/fleetBindings.js');
  const result = withDriveDiscovery({mcpServers: []});
  const foundry = result.mcpServers.filter(r => r.server === 'azure-ai-foundry');
  assert.equal(foundry.length, 1);
  assert.equal(foundry[0].declaredOnly, true);
  assert.equal(foundry[0].transport, 'direct-session');
  assert.equal(withDriveDiscovery(result), result);
});
