process.env.KORENET_API_BASE_URL = 'https://api.fixture.invalid';
process.env.KORE_LICK_HMAC_KEY = require('node:crypto').randomUUID();
process.env.PNR_PREFLIGHT_URL = 'https://pnr.fixture.invalid';
process.env.PNR_PREFLIGHT_TOKEN = require('node:crypto').randomUUID();
const express = require('express');
const { once } = require('node:events');
const { handleMcpHttpRequest } = require('../dist/index.js');

async function replica() {
  const app = express();
  const sessions = new Map();
  app.use(express.json());
  app.all('/mcp', (req, res, next) => handleMcpHttpRequest(sessions, req, res).catch(next));
  const server = app.listen(0, '127.0.0.1');
  await once(server, 'listening');
  const url = 'http://127.0.0.1:' + server.address().port + '/mcp';
  return {
    sessions,
    post: (body, headers = {}) => fetch(url, {
      method: 'POST', body: JSON.stringify(body),
      headers: { 'content-type': 'application/json', accept: 'application/json, text/event-stream', ...headers },
    }),
    close: () => new Promise(resolve => server.close(resolve)),
  };
}

test('discovery alternates replicas without any stored sessions or anonymous tool execution', async () => {
  const a = await replica();
  const b = await replica();
  const list = { jsonrpc: '2.0', id: 'discovery-1', method: 'tools/list', params: {} };
  try {
    for (const node of [a, b, a, b]) {
      const response = await node.post(list);
      expect(response.status).toBe(200);
      expect(response.headers.get('mcp-session-id')).toBeNull();
      const data = await response.json();
      expect(data.id).toBe(list.id);
      expect(data.result.tools.map(tool => tool.name)).toEqual(expect.arrayContaining([
        'golive.getGoLiveReadiness', 'golive.getDeploymentStatus', 'golive.getRolloutHealth',
      ]));
      const proposal = data.result.tools.find(tool => tool.name === 'golive.proposeRolloutRunbook');
      expect(proposal.inputSchema.properties).toEqual(expect.objectContaining({
        rollbackImage: expect.any(Object), sourceCommit: expect.any(Object), execute: expect.any(Object),
      }));
      expect(node.sessions.size).toBe(0);
    }
    const call = { ...list, method: 'tools/call', params: { name: 'golive.getGoLiveReadiness' } };
    for (const body of [call, [list, call], { ...list, id: null }]) {
      const response = await a.post(body);
      expect(response.status).toBe(400);
      await response.text();
    }
    const stale = await b.post(list, { 'mcp-session-id': 'unknown' });
    expect(stale.status).toBe(404);
    await stale.text();
    expect(a.sessions.size + b.sessions.size).toBe(0);
  } finally {
    await Promise.all([a.close(), b.close()]);
  }
}, 15000);
