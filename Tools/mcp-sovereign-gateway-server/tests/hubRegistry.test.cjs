const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { render } = require('../scripts/generateHubRegistry.cjs');
const { fleetMcpUrls, receivesIdentityHeaders } = require('../dist/fleetBindings.js');
const { compareGatewayCatalogue } = require('../dist/managementRead.js');
const { HUB_REGISTRY, HUB_REGISTRY_DIGEST } = require('../dist/managementRegistry.js');

const source = fs.readFileSync(path.resolve(__dirname, '../../../config/fleet/mcp-hub.json'), 'utf8');
const hub = (servers) => JSON.stringify({ version: '1', servers });
const entry = (key, extra = {}) => ({ key, kind: 'Mcp', tier: 'Read', deployed: true, ...extra });

test('committed registry matches the canonical source, independent of line endings', () => {
  const committed = fs.readFileSync(path.resolve(__dirname, '../src/generated/hubRegistry.ts'), 'utf8');
  assert.equal(committed.replace(/\r\n/g, '\n'), render(source));
  assert.equal(render(source.replace(/\r?\n/g, '\r\n')), render(source.replace(/\r\n/g, '\n')));
});

test('generator rejects duplicates, live retirements and external cluster URLs', () => {
  assert.throws(() => render(hub([entry('a'), entry('a')])), /Duplicate/);
  assert.throws(() => render(hub([entry('a'), entry('b', { retired: true, replacedBy: 'a' })])), /retired/);
  assert.throws(() => render(hub([entry('a', { clusterUrl: 'http://example.com/mcp' })])), /clusterUrl/);
  for (const flag of ['retired', 'apiInvoke']) {
    assert.throws(() => render(hub([entry('a', { [flag]: 'true' })])), /must be a boolean/);
  }
});

test('identity headers are withheld from hosts outside the sovereign estate', () => {
  for (const url of ['https://attacker.example/mcp', 'http://mcp-sql.korenet.cloud/mcp', 'http://10.0.0.5/mcp',
    'https://korenet.cloud.attacker.example/mcp', 'not a url']) {
    assert.equal(receivesIdentityHeaders(url), false, url);
  }
  for (const url of ['https://mcp-sql.korenet.cloud/mcp', 'http://mcp-sql.korenet-copilot.svc.cluster.local:8080/mcp',
    'http://127.0.0.1:9000/mcp']) {
    assert.equal(receivesIdentityHeaders(url), true, url);
  }
  const index = fs.readFileSync(path.resolve(__dirname, '../src/index.ts'), 'utf8');
  assert.match(index, /receivesIdentityHeaders\(url\) \? chatGptIdentityHeaders\(bytes\) : \{\}/);
});

test('retired endpoints are rejected and declared Service ports are used', () => {
  assert.throws(() => fleetMcpUrls('postgres', {}), /retired; use sql/);
  for (const name of ['verification', 'skills', 'testing']) {
    assert.deepEqual(fleetMcpUrls(name, {}), [`http://mcp-${name}.korenet-copilot.svc.cluster.local/mcp`]);
  }
  assert.equal(HUB_REGISTRY.find(e => e.key === 'sql').declaredDeployed, true);
});

test('catalogue parity reports digest consistency without inferring health', () => {
  const keys = HUB_REGISTRY.filter(e => e.declaredDeployed && e.kind === 'Mcp').map(e => ({ server: e.key }));
  const planes = HUB_REGISTRY.filter(e => e.declaredDeployed && e.kind === 'ControlPlane').map(e => ({ key: e.key }));
  const registry = { digest: HUB_REGISTRY_DIGEST };
  const parity = compareGatewayCatalogue({ mcpServers: keys, registry }, { controlPlanes: planes, registry });
  assert.deepEqual([parity.expected, parity.observed, parity.missing, parity.unexpected], [45, 45, [], []]);
  assert.equal(parity.configurationDigest.state, 'MATCH');
  assert.equal(compareGatewayCatalogue({ mcpServers: keys }, { controlPlanes: planes }).configurationDigest.state, 'NOT_REPORTED');
  assert.equal(compareGatewayCatalogue({ mcpServers: keys, registry: { digest: 'x' } }, { controlPlanes: planes, registry })
    .configurationDigest.state, 'MISMATCH');
});
