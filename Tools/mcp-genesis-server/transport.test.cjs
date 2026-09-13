const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const net = require('node:net');
const http = require('node:http');
const path = require('node:path');
const { test } = require('node:test');
const { Client } = require('@modelcontextprotocol/sdk/client/index.js');
const { StreamableHTTPClientTransport } = require('@modelcontextprotocol/sdk/client/streamableHttp.js');
const { observeResponseLifecycle } = require('./dist/responseLifecycle.js');

test('an unfinished real POST response reports interruption exactly once', { timeout: 10000 }, async () => {
  const records = [];
  let resolveReport;
  const reported = new Promise(resolve => { resolveReport = resolve; });
  const server = http.createServer((request, response) => {
    request.resume();
    observeResponseLifecycle(response, request.method, (outcome, details) => {
      records.push({ outcome, details });
      resolveReport();
    });
    response.writeHead(200, { 'Content-Type': 'text/event-stream' });
    response.write(': connection opened\n\n');
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  let timeout;
  try {
    const response = await fetch(`http://127.0.0.1:${server.address().port}`, {
      method: 'POST', body: '{}', signal: AbortSignal.timeout(5000),
    });
    assert.equal(response.status, 200);
    await response.body.cancel();
    await Promise.race([
      reported,
      new Promise((_, reject) => { timeout = setTimeout(() => reject(new Error('No POST disconnect event')), 5000); }),
    ]);
  } finally {
    clearTimeout(timeout);
    server.closeAllConnections();
    await new Promise((resolve, reject) => server.close(error => error ? reject(error) : resolve()));
  }
  assert.equal(records.length, 1);
  assert.equal(records[0].outcome, 'interrupted');
  assert.equal(records[0].details.method, 'POST');
  assert.equal(records[0].details.statusCode, 200);
  assert.ok(records[0].details.durationMs >= 0);
  assert.deepEqual(Object.keys(records[0].details).sort(), ['durationMs', 'method', 'statusCode']);
});

async function startServer() {
  const reservation = net.createServer();
  reservation.listen(0, '127.0.0.1');
  await once(reservation, 'listening');
  const port = reservation.address().port;
  await new Promise((resolve, reject) => reservation.close(error => error ? reject(error) : resolve()));

  const environment = { MCP_HTTP_ENABLED: 'true', HEALTH_PORT: String(port) };
  for (const name of ['PATH', 'SystemRoot', 'TEMP', 'TMP']) {
    if (process.env[name]) environment[name] = process.env[name];
  }
  const child = spawn(process.execPath, [path.join(__dirname, 'dist/index.js')], {
    env: environment,
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  const closed = once(child, 'close');
  const logRecords = [];
  let pendingLog = '';
  child.stdout.on('data', chunk => {
    pendingLog += chunk.toString();
    const lines = pendingLog.split('\n');
    pendingLog = lines.pop();
    for (const line of lines) {
      if (line.trim()) logRecords.push(JSON.parse(line));
    }
  });
  child.stderr.resume();
  try {
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => finish(new Error('Genesis startup timed out')), 15000);
      let output = '';
      function finish(error) {
        clearTimeout(timer);
        child.off('error', onError);
        child.off('exit', onExit);
        child.stdout.off('data', onData);
        child.stdout.resume();
        if (error) reject(error);
        else resolve();
      }
      function onError() { finish(new Error('Genesis process could not start')); }
      function onExit() { finish(new Error('Genesis exited before startup')); }
      function onData(chunk) {
        output = (output + chunk.toString()).slice(-8192);
        if (output.includes('Health server listening')) finish();
      }
      child.once('error', onError);
      child.once('exit', onExit);
      child.stdout.on('data', onData);
    });

    return { child, closed, logRecords, base: `http://127.0.0.1:${port}` };
  } catch (error) {
    child.kill();
    await closed;
    throw error;
  }
}

test('stateless HTTP responses survive alternating replicas without cookies', { timeout: 45000 }, async () => {
  const servers = [];
  const client = new Client({ name: 'genesis-transport-test', version: '1.0.0' });
  const responses = [];
  let requestNumber = 0;
  try {
    servers.push(await startServer());
    servers.push(await startServer());
    const base = servers[0].base;
    const health = await fetch(`${base}/healthz`, { signal: AbortSignal.timeout(5000) });
    assert.equal(health.status, 200);
    assert.equal((await health.json()).postgresConfigured, false);
    const readiness = await fetch(`${base}/readyz`, { signal: AbortSignal.timeout(5000) });
    assert.equal(readiness.status, 503);
    await readiness.body.cancel();

    const transport = new StreamableHTTPClientTransport(new URL(`${base}/mcp`), {
      fetch: async (_url, options) => {
        const headers = new Headers(options?.headers);
        assert.equal(headers.has('cookie'), false);
        assert.equal(headers.has('mcp-session-id'), false);
        const replica = requestNumber++ % servers.length;
        const response = await fetch(`${servers[replica].base}/mcp`, {
          ...options,
          signal: AbortSignal.any([...(options?.signal ? [options.signal] : []), AbortSignal.timeout(5000)]),
        });
        assert.equal(response.headers.get('mcp-session-id'), null);
        responses.push({ replica, status: response.status, contentType: response.headers.get('content-type') });
        if (response.status === 200) assert.match(response.headers.get('content-type'), /^application\/json/);
        return response;
      },
    });
    await client.connect(transport, { timeout: 10000 });
    assert.equal(transport.sessionId, undefined);
    const catalog = await client.listTools({}, { timeout: 5000 });
    assert.ok(catalog.tools.some(tool => tool.name === 'genesis_listAnchors'));
    assert.equal(transport.sessionId, undefined);
    for (const correlationId of [
      'ecc62194-db46-45a7-b4eb-eddb0b433d06',
      'd74a5c0d-5f08-4b22-8c81-5d9e1bba3e26',
    ]) {
      const result = await client.callTool({
        name: 'genesis_getAnchor', arguments: { correlationId },
      }, undefined, { timeout: 5000 });
      assert.equal(result.isError, true);
      const payload = JSON.parse(result.content[0].text);
      assert.equal(payload.correlationId, correlationId);
      assert.equal(payload.status, 'ERROR');
      assert.equal(transport.sessionId, undefined);
    }

    const staleSession = await fetch(`${base}/mcp`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json, text/event-stream',
        'mcp-session-id': 'unknown-test-session',
      },
      body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/list', params: {} }),
      signal: AbortSignal.timeout(5000),
    });
    assert.equal(staleSession.status, 200);
    assert.ok((await staleSession.json()).result.tools.some(tool => tool.name === 'genesis_listAnchors'));

    const untrustedCorrelation = 'untrusted-header-value';
    const rejected = await fetch(`${base}/mcp`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json, text/event-stream',
        'x-correlation-id': untrustedCorrelation,
        'mcp-session-id': 'unknown-test-session',
      },
      body: JSON.stringify({ jsonrpc: '2.0', id: 2, method: 'tools/list' }),
      signal: AbortSignal.timeout(5000),
    });
    assert.equal(rejected.status, 200);
    assert.match(rejected.headers.get('x-correlation-id'), /^[0-9a-f-]{36}$/);
    await rejected.body.cancel();

    for (const method of ['GET', 'DELETE']) {
      const response = await fetch(`${base}/mcp`, { method, signal: AbortSignal.timeout(5000) });
      assert.equal(response.status, 405);
      assert.equal(response.headers.get('allow'), 'POST');
      await response.json();
    }
    assert.ok(!JSON.stringify(servers.flatMap(server => server.logRecords)).includes(untrustedCorrelation));
    assert.deepEqual([...new Set(responses.filter(response => response.status === 200).map(response => response.replica))].sort(), [0, 1]);
    assert.ok(!responses.some(response => response.status === 404));
  } finally {
    try {
      await client.close();
    } finally {
      for (const server of servers) server.child.kill();
      await Promise.all(servers.map(server => server.closed));
    }
  }
  for (const correlationId of [
    'ecc62194-db46-45a7-b4eb-eddb0b433d06',
    'd74a5c0d-5f08-4b22-8c81-5d9e1bba3e26',
  ]) {
    const completed = servers.flatMap(server => server.logRecords).filter(record => record.correlationId === correlationId
      && record.message === 'MCP_HTTP_RESPONSE_FINISHED');
    assert.equal(completed.length, 1);
    assert.equal(completed[0].data.statusCode, 200);
    assert.ok(completed[0].data.durationMs >= 0);
    assert.deepEqual(Object.keys(completed[0].data).sort(), ['durationMs', 'method', 'statusCode']);
  }
});