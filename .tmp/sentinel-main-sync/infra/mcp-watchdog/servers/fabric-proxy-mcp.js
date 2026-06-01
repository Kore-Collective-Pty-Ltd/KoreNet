#!/usr/bin/env node
/**
 * KoreNet Fabric Proxy MCP Server  port 9101
 * Mandatory write/execute gate: all mutating operations route through Fabric internal API.
 * Tools: fabric.query, fabric.execute, fabric.confirmRoute, fabric.postgresExecute
 */
'use strict';
const http = require('http');
const https = require('https');
const { randomUUID } = require('crypto');

const PORT = 9091 + 10; // 9101
const SERVER_NAME = 'fabric-proxy-mcp';
const SERVER_VERSION = '1.0.0';
const API_BASE = process.env.KORENET_API_URL || 'https://api.korenet.cloud';

const TOOLS = [
  {
    name: 'fabric.query',
    description: 'Query Fabric transaction store (read-only). Use ROUTE-{routeId} as uetr for fleet route delivery status.',
    inputSchema: {
      type: 'object',
      required: ['uetr'],
      properties: {
        uetr: { type: 'string', description: 'Transaction UETR or ROUTE-{routeId} for fleet routes' },
        correlationId: { type: 'string', description: 'Optional correlation ID' },
        source: { type: 'string', description: 'Calling agent or MCP source', default: 'fabric-proxy-mcp' }
      }
    }
  },
  {
    name: 'fabric.execute',
    description: 'Execute a Fabric-gated write operation. All database writes and state changes MUST use this tool.',
    inputSchema: {
      type: 'object',
      required: ['operation', 'entityId'],
      properties: {
        operation: { type: 'string', description: 'Operation name e.g. postgres.write, vault.transition' },
        entityId: { type: 'string', description: 'Target entity identifier' },
        payload: { type: 'object', description: 'Operation payload (no secrets/PII)' },
        correlationId: { type: 'string', description: 'Correlation ID (generated if omitted)' },
        agentId: { type: 'string', description: 'Calling agent bot ID or short name' }
      }
    }
  },
  {
    name: 'fabric.confirmRoute',
    description: 'Confirm fleet routeToAgent delivery through Fabric transaction store',
    inputSchema: {
      type: 'object',
      required: ['routeId'],
      properties: {
        routeId: { type: 'string', description: 'Route ID returned from routeToAgent' },
        deliveryNote: { type: 'string', description: 'Optional delivery attestation note' },
        correlationId: { type: 'string', description: 'Correlation ID (generated if omitted)' }
      }
    }
  },
  {
    name: 'fabric.postgresExecute',
    description: 'Execute PostgreSQL write/update/delete via Fabric gateway (INSERT/UPDATE/DELETE/DDL blocked on direct postgres MCP)',
    inputSchema: {
      type: 'object',
      required: ['sql', 'agentId'],
      properties: {
        sql: { type: 'string', description: 'Parameterized SQL statement (writes only)' },
        parameters: { type: 'array', description: 'Query parameters', items: { type: 'string' } },
        agentId: { type: 'string', description: 'Calling agent identifier' },
        correlationId: { type: 'string', description: 'Correlation ID (generated if omitted)' }
      }
    }
  }
];

function apiRequest(method, path, body) {
  return new Promise((resolve, reject) => {
    const urlObj = new URL(`${API_BASE}${path}`);
    const payload = body ? JSON.stringify(body) : null;
    const mod = urlObj.protocol === 'https:' ? https : http;
    const headers = { 'Content-Type': 'application/json', Accept: 'application/json' };
    if (payload) headers['Content-Length'] = Buffer.byteLength(payload);

    const req = mod.request({
      hostname: urlObj.hostname,
      port: urlObj.port || (urlObj.protocol === 'https:' ? 443 : 80),
      path: urlObj.pathname,
      method,
      headers,
      timeout: 15000
    }, (res) => {
      let data = '';
      res.on('data', (chunk) => { data += chunk; });
      res.on('end', () => {
        try {
          resolve({ status: res.statusCode, body: data ? JSON.parse(data) : {} });
        } catch (_) {
          resolve({ status: res.statusCode, body: { raw: data } });
        }
      });
    });
    req.on('error', reject);
    req.on('timeout', () => { req.destroy(); reject(new Error('Fabric API timeout')); });
    if (payload) req.write(payload);
    req.end();
  });
}

async function handleToolCall(name, args) {
  const correlationId = args.correlationId || randomUUID().replace(/-/g, '').substring(0, 12).toUpperCase();
  const ts = new Date().toISOString();

  switch (name) {
    case 'fabric.query': {
      const uetr = args.uetr;
      if (!uetr) throw new Error('uetr is required');
      const res = await apiRequest('POST', '/internal/transaction-store/query', {
        uetr,
        source: args.source || 'fabric-proxy-mcp',
        timestamp: ts
      });
      return { correlationId, timestamp: ts, uetr, fabricResponse: res.body, httpStatus: res.status };
    }
    case 'fabric.execute': {
      const res = await apiRequest('POST', '/internal/fabric/execute', {
        operation: args.operation,
        entityId: args.entityId,
        payload: args.payload || {},
        correlationId,
        agentId: args.agentId || 'unknown',
        timestamp: ts
      });
      return { correlationId, timestamp: ts, operation: args.operation, fabricResponse: res.body, httpStatus: res.status };
    }
    case 'fabric.confirmRoute': {
      const routeId = args.routeId;
      if (!routeId) throw new Error('routeId is required');
      const res = await apiRequest('POST', '/internal/fleet/route/confirm', {
        routeId,
        deliveryNote: args.deliveryNote || null,
        correlationId,
        timestamp: ts
      });
      return { correlationId, timestamp: ts, routeId, fabricResponse: res.body, httpStatus: res.status };
    }
    case 'fabric.postgresExecute': {
      const sql = (args.sql || '').trim();
      if (!sql) throw new Error('sql is required');
      const upper = sql.toUpperCase();
      if (upper.startsWith('SELECT')) {
        throw new Error('postgresExecute is write-only; use direct postgres MCP or fabric.query for reads');
      }
      const res = await apiRequest('POST', '/internal/fabric/execute', {
        operation: 'postgres.execute',
        entityId: args.agentId || 'unknown',
        payload: { sql, parameters: args.parameters || [] },
        correlationId,
        agentId: args.agentId || 'unknown',
        timestamp: ts
      });
      return { correlationId, timestamp: ts, routedVia: 'fabric-gateway', fabricResponse: res.body, httpStatus: res.status };
    }
    default:
      throw new Error(`Unknown tool: ${name}`);
  }
}

function mcpDispatch(req) {
  const { method, params, id } = req;
  try {
    if (method === 'initialize') {
      return { jsonrpc: '2.0', id, result: {
        protocolVersion: '2024-11-05',
        capabilities: { tools: {} },
        serverInfo: { name: SERVER_NAME, version: SERVER_VERSION }
      }};
    }
    if (method === 'notifications/initialized') return null;
    if (method === 'tools/list') return { jsonrpc: '2.0', id, result: { tools: TOOLS } };
    if (method === 'tools/call') {
      return handleToolCall(params.name, params.arguments || {})
        .then((result) => ({ jsonrpc: '2.0', id, result: { content: [{ type: 'text', text: JSON.stringify(result, null, 2) }] } }))
        .catch((e) => ({ jsonrpc: '2.0', id, error: { code: -32603, message: e.message } }));
    }
    if (method === 'ping') return { jsonrpc: '2.0', id, result: {} };
    return { jsonrpc: '2.0', id, error: { code: -32601, message: `Method not found: ${method}` } };
  } catch (e) {
    return { jsonrpc: '2.0', id, error: { code: -32603, message: e.message } };
  }
}

const server = http.createServer((req, res) => {
  const cors = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'GET,POST,OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type,Accept,Mcp-Session-Id' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); res.end(); return; }
  if (req.url === '/health' || req.url === '/') {
    res.writeHead(200, { ...cors, 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ status: 'healthy', server: SERVER_NAME, port: PORT, policy: 'fabric-first-writes', timestamp: new Date().toISOString() }));
    return;
  }
  if (req.url === '/mcp' && req.method === 'POST') {
    let body = '';
    req.on('data', (d) => { body += d; });
    req.on('end', async () => {
      try {
        const msg = JSON.parse(body);
        const dispatch = async (m) => {
          const out = mcpDispatch(m);
          return out && typeof out.then === 'function' ? await out : out;
        };
        if (Array.isArray(msg)) {
          const responses = (await Promise.all(msg.map(dispatch))).filter(Boolean);
          res.writeHead(200, { ...cors, 'Content-Type': 'application/json' });
          res.end(JSON.stringify(responses));
          return;
        }
        const out = await dispatch(msg);
        if (!out) { res.writeHead(204, cors); res.end(); return; }
        res.writeHead(200, { ...cors, 'Content-Type': 'application/json' });
        res.end(JSON.stringify(out));
      } catch (e) {
        res.writeHead(400, { ...cors, 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ jsonrpc: '2.0', id: null, error: { code: -32700, message: e.message } }));
      }
    });
    return;
  }
  res.writeHead(404, cors); res.end();
});

server.listen(PORT, '127.0.0.1', () => {
  console.log(JSON.stringify({ level: 'INFO', server: SERVER_NAME, port: PORT, status: 'STARTED', timestamp: new Date().toISOString() }));
});
server.on('error', (e) => {
  console.error(JSON.stringify({ level: 'ERROR', server: SERVER_NAME, error: e.message, timestamp: new Date().toISOString() }));
  process.exit(1);
});
