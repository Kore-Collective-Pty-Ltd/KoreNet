import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import express from 'express';
import type { AddressInfo } from 'node:net';
import { handleStatelessMcpHttpRequest } from './statelessMcpHttp';

function createServer(): McpServer {
  const server = new McpServer({ name: 'stateless-test', version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (server.tool as any)('echo', 'Return a fixed response.', {}, async () => ({
    content: [{ type: 'text' as const, text: 'ok' }],
  }));
  return server;
}

describe('stateless MCP HTTP transport', () => {
  it('serves initialize, notification, and tools/call without a session cookie or id', async () => {
    const app = express();
    app.use(express.json());
    app.all('/mcp', async (req, res, next) => {
      try {
        await handleStatelessMcpHttpRequest(createServer, req, res);
      } catch (error: unknown) {
        next(error);
      }
    });
    const listener = app.listen(0, '127.0.0.1');
    await new Promise<void>((resolve) => listener.once('listening', resolve));
    const port = (listener.address() as AddressInfo).port;
    const url = `http://127.0.0.1:${port}/mcp`;
    const headers = {
      Accept: 'application/json, text/event-stream',
      'Content-Type': 'application/json',
    };

    try {
      const initialize = await fetch(url, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          jsonrpc: '2.0',
          id: 1,
          method: 'initialize',
          params: {
            protocolVersion: '2025-03-26',
            capabilities: {},
            clientInfo: { name: 'stateless-test', version: '1.0.0' },
          },
        }),
      });
      expect(initialize.status).toBe(200);
      expect(initialize.headers.get('mcp-session-id')).toBeNull();

      const initialized = await fetch(url, {
        method: 'POST',
        headers,
        body: JSON.stringify({ jsonrpc: '2.0', method: 'notifications/initialized' }),
      });
      expect(initialized.status).toBe(202);

      const call = await fetch(url, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          jsonrpc: '2.0',
          id: 2,
          method: 'tools/call',
          params: { name: 'echo', arguments: {} },
        }),
      });
      expect(call.status).toBe(200);
      const body = await call.text();
      expect(body).toContain('"text":"ok"');
    } finally {
      await new Promise<void>((resolve, reject) => listener.close((error) => error ? reject(error) : resolve()));
    }
  });
});
