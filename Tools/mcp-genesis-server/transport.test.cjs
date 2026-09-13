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

test('real HTTP transport delivers correlated errors and reuses its session without database credentials', { timeout: 30000 }, async () => {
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
  const client = new Client({ name: 'genesis-transport-test', version: '1.0.0' });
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

    const base = `http://127.0.0.1:${port}`;
    const health = await fetch(`${base}/healthz`, { signal: AbortSignal.timeout(5000) });
    assert.equal(health.status, 200);
    assert.equal((await health.json()).postgresConfigured, false);
    const readiness = await fetch(`${base}/readyz`, { signal: AbortSignal.timeout(5000) });
    assert.equal(readiness.status, 503);
    await readiness.body.cancel();

    const transport = new StreamableHTTPClientTransport(new URL(`${base}/mcp`));
    await client.connect(transport, { timeout: 10000 });
    const sessionId = transport.sessionId;
    assert.ok(sessionId);
    const catalog = await client.listTools({}, { timeout: 5000 });
    assert.ok(catalog.tools.some(tool => tool.name === 'genesis_listAnchors'));
    assert.equal(transport.sessionId, sessionId);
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
      assert.equal(transport.sessionId, sessionId);
    }

    const missingSession = await fetch(`${base}/mcp`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json, text/event-stream',
        'mcp-session-id': 'unknown-test-session',
      },
      body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/list', params: {} }),
      signal: AbortSignal.timeout(5000),
    });
    assert.equal(missingSession.status, 404);
    assert.equal((await missingSession.json()).error.code, -32001);

    const untrustedCorrelation = 'untrusted-header-value';
    const rejected = await fetch(`${base}/mcp`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'x-correlation-id': untrustedCorrelation,
        'mcp-session-id': 'unknown-test-session',
      },
      body: JSON.stringify({ jsonrpc: '2.0', id: 2, method: 'tools/list' }),
      signal: AbortSignal.timeout(5000),
    });
    assert.equal(rejected.status, 404);
    assert.match(rejected.headers.get('x-correlation-id'), /^[0-9a-f-]{36}$/);
    await rejected.body.cancel();

    const initialization = await fetch(`${base}/mcp`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' },
      body: JSON.stringify({
        jsonrpc: '2.0', id: 3, method: 'initialize',
        params: {
          protocolVersion: '2025-11-25', capabilities: {},
          clientInfo: { name: 'genesis-stream-test', version: '1.0.0' },
        },
      }),
      signal: AbortSignal.timeout(5000),
    });
    assert.equal(initialization.status, 200);
    const streamSessionId = initialization.headers.get('mcp-session-id');
    assert.ok(streamSessionId);
    await initialization.text();
    const streamCorrelation = '7e455e63-3e63-41b2-ad47-c436b4a57db0';
    let stopObserving;
    const interrupted = new Promise((resolve, reject) => {
      stopObserving = () => {
        clearTimeout(timer);
        child.stdout.off('data', onData);
        resolve(null);
      };
      const timer = setTimeout(() => {
        child.stdout.off('data', onData);
        reject(new Error('Missing stream interruption diagnostic'));
      }, 5000);
      function onData() {
        const record = logRecords.find(entry => entry.correlationId === streamCorrelation
          && entry.message === 'MCP_HTTP_EVENT_STREAM_CLOSED');
        if (record) {
          clearTimeout(timer);
          child.stdout.off('data', onData);
          resolve(record);
        }
      }
      child.stdout.on('data', onData);
    });
    const controller = new AbortController();
    try {
      const stream = await fetch(`${base}/mcp`, {
        headers: {
          Accept: 'text/event-stream',
          'mcp-session-id': streamSessionId,
          'mcp-protocol-version': '2025-11-25',
          'x-correlation-id': streamCorrelation,
        },
        signal: AbortSignal.any([controller.signal, AbortSignal.timeout(5000)]),
      });
      assert.equal(stream.status, 200);
      await stream.body.cancel();
      const record = await interrupted;
      assert.equal(record.data.method, 'GET');
      assert.equal(record.severity, 'LOW');
    } finally {
      controller.abort();
      stopObserving();
    }
    assert.ok(!JSON.stringify(logRecords).includes(untrustedCorrelation));
  } finally {
    try {
      await client.close();
    } finally {
      child.kill();
      await closed;
    }
  }
  for (const correlationId of [
    'ecc62194-db46-45a7-b4eb-eddb0b433d06',
    'd74a5c0d-5f08-4b22-8c81-5d9e1bba3e26',
  ]) {
    const completed = logRecords.filter(record => record.correlationId === correlationId
      && record.message === 'MCP_HTTP_RESPONSE_FINISHED');
    assert.equal(completed.length, 1);
    assert.equal(completed[0].data.statusCode, 200);
    assert.ok(completed[0].data.durationMs >= 0);
    assert.deepEqual(Object.keys(completed[0].data).sort(), ['durationMs', 'method', 'statusCode']);
  }
});