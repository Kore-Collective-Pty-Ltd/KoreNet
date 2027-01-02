const { test } = require('node:test');
const assert = require('node:assert/strict');
const express = require('express');
const { AsyncLocalStorage } = require('node:async_hooks');
const { McpServer } = require('@modelcontextprotocol/sdk/server/mcp.js');
const { Client } = require('@modelcontextprotocol/sdk/client/index.js');
const { InMemoryTransport } = require('@modelcontextprotocol/sdk/inMemory.js');
const { StreamableHTTPClientTransport } = require('@modelcontextprotocol/sdk/client/streamableHttp.js');
const { ToolListChangedNotificationSchema } = require('@modelcontextprotocol/sdk/types.js');
const { prepareHubToolPalette } = require('../dist/hubToolPalette.js');
const { createSessionfulMcpHandler } = require('../dist/hubSessions.js');
const parse = result => JSON.parse(result.content[0].text);
function makeServer(calls = [], enabled = true) {
  const server = new McpServer({ name: 'test-hub', version: '1.0.0' });
  const palette = prepareHubToolPalette(server);
  server.tool('korenet_discover', 'Discover fleet', {}, async () => ({ content: [] }));
  server.tool('azure_health', 'Azure subscription health', {}, async () => ({ content: [] }));
  server.tool('sql_health', 'SQL connection health', {}, async () => ({ content: [] }));
  palette.install({ enabled, discover: async (name, cursor) => {
    if (name === 'broken') throw new Error('unreachable');
    return { tools: [{ name: 'upstream_read', description: 'Read upstream health', inputSchema: { type: 'object', properties: { id: { type: 'string' } } } }], nextCursor: cursor ? undefined : 'page2' };
  }, call: async (server, name, args) => { calls.push({ server, name, args }); return { ok: true }; }, audit: () => {} });
  return server;
}
async function connect(t, server) {
  const [a, b] = InMemoryTransport.createLinkedPair();
  const client = new Client({ name: 'test', version: '1.0.0' });
  await Promise.all([server.connect(a), client.connect(b)]);
  t.after(async () => { await client.close(); await server.close(); }); return client;
}
test('small pinned palette searches complete gateway catalogue and swaps native tools', async t => {
  const client = await connect(t, makeServer());
  let notifications = 0;
  client.setNotificationHandler(ToolListChangedNotificationSchema, async () => { notifications++; });
  assert.equal((await client.listTools()).tools.some(x => x.name === 'azure_health'), false);
  const found = parse(await client.callTool({ name: 'hub_search_tools', arguments: { query: 'Azure' } }));
  assert.equal(found.tools[0].name, 'azure_health'); assert.equal(found.catalogueSize, 3);
  const changed = parse(await client.callTool({ name: 'hub_swap_tools', arguments: { names: ['azure_health'], expectedRevision: found.revision } }));
  assert.equal(changed.authorizationChanged, false);
  assert.ok((await client.listTools()).tools.some(x => x.name === 'azure_health'));
  await client.callTool({ name: 'hub_swap_tools', arguments: { names: ['sql_health'], expectedRevision: changed.revision } });
  const names = (await client.listTools()).tools.map(x => x.name);
  assert.ok(names.includes('sql_health')); assert.ok(!names.includes('azure_health')); assert.ok(names.includes('hub_search_tools'));
  assert.ok(notifications > 0);
});
test('stale and unknown selections leave active palette untouched', async t => {
  const client = await connect(t, makeServer());
  assert.equal(parse(await client.callTool({ name: 'hub_swap_tools', arguments: { names: ['missing'], expectedRevision: 0 } })).status, 'UNKNOWN_TOOLS');
  assert.equal(parse(await client.callTool({ name: 'hub_swap_tools', arguments: { names: ['sql_health'], expectedRevision: 1 } })).status, 'STALE_SELECTION');
  assert.equal((await client.listTools()).tools.some(x => x.name === 'sql_health'), false);
});
test('separate MCP sessions cannot affect each other', async t => {
  const a = await connect(t, makeServer()), b = await connect(t, makeServer());
  await a.callTool({ name: 'hub_swap_tools', arguments: { names: ['sql_health'], expectedRevision: 0 } });
  assert.ok((await a.listTools()).tools.some(x => x.name === 'sql_health'));
  assert.equal((await b.listTools()).tools.some(x => x.name === 'sql_health'), false);
});
test('upstream discovery is paginated, selection is inert and calls use existing transport', async t => {
  const calls = []; const client = await connect(t, makeServer(calls));
  const discovery = parse(await client.callTool({ name: 'hub_discover_server', arguments: { server: 'sql' } }));
  assert.equal(discovery.nextCursor, 'page2'); assert.equal(calls.length, 0);
  const name = discovery.added[0];
  assert.equal((await client.listTools()).tools.some(x => x.name === name), false);
  await client.callTool({ name: 'hub_swap_tools', arguments: { names: [name], expectedRevision: discovery.revision } });
  assert.equal(calls.length, 0);
  await client.callTool({ name, arguments: { args: { id: 'record-1' } } });
  assert.deepEqual(calls, [{ server: 'sql', name: 'upstream_read', args: { id: 'record-1' } }]);
  const failed = await client.callTool({ name: 'hub_discover_server', arguments: { server: 'broken' } });
  assert.equal(failed.isError, true);
});
test('feature off preserves the full original list', async t => {
  const client = await connect(t, makeServer([], false));
  assert.deepEqual((await client.listTools()).tools.map(x => x.name).sort(), ['azure_health', 'korenet_discover', 'sql_health']);
});
test('HTTP palette persists across requests and rejects another authenticated principal', { timeout: 10000 }, async t => {
  const identity = new AsyncLocalStorage();
  const handler = createSessionfulMcpHandler({ createServer: () => makeServer(), principal: () => identity.getStore(), maxSessions: 2 });
  const app = express(); app.use(express.json());
  app.all('/mcp', (req, res) => identity.run(req.header('test-principal'), () => handler(req, res).catch(() => { if (!res.headersSent) res.status(500).end(); })));
  const server = app.listen(0, '127.0.0.1'); await new Promise(r => server.once('listening', r));
  const url = new URL(`http://127.0.0.1:${server.address().port}/mcp`);
  const transport = new StreamableHTTPClientTransport(url, { requestInit: { headers: { 'test-principal': 'user-a' } } });
  const client = new Client({ name: 'http-test', version: '1.0.0' }); await client.connect(transport);
  t.after(async () => { await transport.terminateSession(); await client.close(); server.closeAllConnections(); await new Promise(r => server.close(r)); });
  await client.callTool({ name: 'hub_swap_tools', arguments: { names: ['azure_health'], expectedRevision: 0 } });
  assert.ok((await client.listTools()).tools.some(x => x.name === 'azure_health'));
  const denied = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json', 'mcp-session-id': transport.sessionId, 'test-principal': 'user-b' }, body: JSON.stringify({ jsonrpc: '2.0', id: 10, method: 'tools/list' }) });
  assert.equal(denied.status, 403);
  const noSession = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json', 'test-principal': 'user-a' }, body: JSON.stringify({ jsonrpc: '2.0', id: 11, method: 'tools/list' }) });
  assert.equal(noSession.status, 400);
});

test('a failed server factory releases its only initialization slot', async () => {
  let attempts = 0;
  const handler = createSessionfulMcpHandler({
    principal: () => 'test-principal',
    maxSessions: 1,
    createServer: () => { attempts++; throw new Error('fixture startup failure'); },
  });
  const req = { method: 'POST', header: () => undefined, body: { method: 'initialize' } };
  const res = { status: () => { throw new Error('leaked session slot'); } };
  await assert.rejects(handler(req, res), /fixture startup failure/);
  await assert.rejects(handler(req, res), /fixture startup failure/);
  assert.equal(attempts, 2);
});

test('failed connection is cleaned up and does not strand capacity', async () => {
  let closed = 0;
  const handler = createSessionfulMcpHandler({
    principal: () => 'test-principal',
    maxSessions: 1,
    createServer: () => ({
      connect: async () => { throw new Error('fixture connection failure'); },
      close: async () => { closed++; },
    }),
  });
  const req = { method: 'POST', header: () => undefined, body: { method: 'initialize' } };
  const res = { status: () => { throw new Error('leaked session slot'); } };
  await assert.rejects(handler(req, res), /fixture connection failure/);
  await assert.rejects(handler(req, res), /fixture connection failure/);
  assert.equal(closed, 2);
});

test('real gateway can register, list and call both diagnostic spellings offline', async t => {
  const { createMcpServer } = require('../dist/index.js');
  const client = await connect(t, createMcpServer());
  const names = new Set((await client.listTools()).tools.map(tool => tool.name));
  for (const name of ['korenet.discover', 'fabric.health', 'agents.discover', 'executor.readiness']) {
    assert.ok(names.has(name), name);
    assert.ok(names.has(name.replaceAll('.', '_')), name);
  }
  for (const name of ['executor.requirements', 'executor_requirements']) {
    const correlationId = require('node:crypto').randomUUID();
    const reply = await client.callTool({ name, arguments: { correlationId } });
    assert.ok(!reply.isError);
    assert.equal(parse(reply).provenance.correlationId, correlationId);
  }
});

test('all governed Entra entitlement aliases register with raw argument schemas and plan without granting', async t => {
  const { createMcpServer } = require('../dist/index.js');
  const client = await connect(t, createMcpServer());
  const catalogue = new Map((await client.listTools()).tools.map(tool => [tool.name, tool]));
  for (const operation of ['discover', 'status', 'plan', 'validate', 'request', 'approval_status', 'reconcile', 'audit', 'revocation_request']) {
    const name = 'entra.entitlement.' + operation;
    for (const alias of [name, name.replaceAll('.', '_')]) {
      const registration = catalogue.get(alias);
      assert.ok(registration, alias);
      assert.equal(registration.inputSchema.type, 'object');
      assert.equal(registration.inputSchema.properties.correlationId.type, 'string');
      assert.equal(registration.inputSchema.properties.exp.type, 'number');
    }
  }
  for (const name of ['entra.entitlement.plan', 'entra_entitlement_plan']) {
    const correlationId = require('node:crypto').randomUUID();
    const reply = await client.callTool({ name, arguments: { correlationId } });
    assert.ok(!reply.isError);
    const payload = parse(reply);
    assert.equal(payload.provenance.correlationId, correlationId);
    assert.equal(payload.result.classification, 'ENTITLEMENT_PLAN');
    assert.equal(payload.result.status, 'NOT_PROVISIONED');
    assert.deepEqual(payload.result.grants, []);
  }
});

test('transport failures preserve batch ids, null ids and per-call correlation', () => {
  const { transportFailure } = require('../dist/index.js');
  const uuid = require('node:crypto').randomUUID();
  const rpc = { method: 'tools/call', params: { arguments: { correlationId: uuid, private: 'never echo' } } };
  const body = [{ ...rpc, id: null }, { ...rpc, id: 0 }, { method: 'ping', id: 'x' }, rpc, { id: 2, result: {} }];
  const replies = transportFailure(body, 'fallback', 'HANDLE');
  assert.deepEqual(replies.map(r => r.id), [null, 0, 'x']);
  assert.deepEqual(replies.map(r => r.error.data.correlationId), [uuid, uuid, 'fallback']);
  assert.ok(replies.every(r => r.error.data.outcome === 'UNKNOWN'));
  assert.ok(!JSON.stringify(replies).includes('never echo'));
  assert.equal(transportFailure(body[0], uuid, 'REGISTER').error.data.outcome, 'NOT_DISPATCHED');
  assert.equal(transportFailure(rpc, uuid, 'HANDLE'), undefined);
});

test('partial responses end with a correlated SSE error or abort incomplete JSON', () => {
  const { endFailedMcpResponse } = require('../dist/index.js');
  const request = { method: 'tools/call', id: 0 };
  let output;
  const res = { headersSent: true, end: data => { output = data; }, getHeader: () => 'text/event-stream; charset=utf-8' };
  endFailedMcpResponse(res, request, 'trace', 'HANDLE');
  const reply = JSON.parse(output.split('data: ')[1]);
  assert.equal(reply.id, 0);
  assert.equal(reply.error.data.outcome, 'UNKNOWN');
  assert.equal(reply.error.data.correlationId, 'trace');
  let destroyed = false;
  endFailedMcpResponse({ ...res, getHeader: () => 'application/json', destroy: () => { destroyed = true; } }, request, 'trace', 'HANDLE');
  assert.ok(destroyed);
});

test('an unacknowledged initialization releases capacity for a fresh session', async t => {
  const app = express();
  app.use(express.json());
  const handler = createSessionfulMcpHandler({
    principal: () => 'session-test', maxSessions: 1, initializationAckMs: 100,
    createServer: () => makeServer(),
  });
  app.all('/mcp', (req, res, next) => handler(req, res).catch(next));
  const server = app.listen(0, '127.0.0.1');
  await new Promise(resolve => server.once('listening', resolve));
  t.after(async () => { server.closeAllConnections(); await new Promise(resolve => server.close(resolve)); });
  const url = 'http://127.0.0.1:' + server.address().port + '/mcp';
  const headers = { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' };
  const body = JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'initialize',
    params: { protocolVersion: '2025-03-26', capabilities: {}, clientInfo: { name: 'retry', version: '1' } } });
  const first = await fetch(url, { method: 'POST', headers, body });
  assert.equal(first.status, 200);
  const oldId = first.headers.get('mcp-session-id');
  assert.ok(oldId);
  await first.text();
  await new Promise(resolve => setTimeout(resolve, 250));
  const retry = await fetch(url, { method: 'POST', headers, body });
  assert.equal(retry.status, 200);
  assert.notEqual(retry.headers.get('mcp-session-id'), oldId);
  await retry.text();
  const stale = await fetch(url, { method: 'POST', headers: { ...headers, 'mcp-session-id': oldId }, body });
  assert.equal(stale.status, 404);
  await stale.text();
});
