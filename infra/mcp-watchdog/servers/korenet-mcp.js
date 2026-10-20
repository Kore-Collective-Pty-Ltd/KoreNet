#!/usr/bin/env node
/**
 * KoreNet Settlement Observability MCP Server — port 9091
 * Implements MCP HTTP (Streamable HTTP) transport using only Node.js built-ins.
 * Tools: getSettlementTotals, getPendingSettlements, getReconciliationSummary,
 *        getExceptionSummary, getSlaStatus
 *
 * Reads live settlement observability data from the KoreNet API. Mirrors the
 * deployed Tools/mcp-korenet-server contract (same paths + env). Fails closed:
 * if the API base URL is not configured or the API returns a non-2xx status,
 * the tool call surfaces a real error instead of canned data.
 */
'use strict';
const http = require('http');
const https = require('https');
const { randomUUID } = require('crypto');

const PORT = 9091;
const SERVER_NAME = 'korenet-mcp';
const SERVER_VERSION = '1.1.0';

// No canned fallback: the API base URL must be configured or tools fail closed.
const KORENET_API_BASE_URL =
  (process.env.KORENET_API_BASE_URL || process.env.KORENET_API_URL || '').replace(/\/+$/, '');
const KORENET_API_TOKEN =
  process.env.KORENET_MCP_JWT || process.env.KORENET_API_TOKEN || process.env.KORENET_BEARER_TOKEN || '';
const KORENET_API_TIMEOUT_MS = Number(process.env.KORENET_API_TIMEOUT_MS || 15000);

const TOOLS = [
  {
    name: 'korenet.getSettlementTotals',
    description: 'Read settlement totals by window/corridor from KoreNet S.A.T.O.S.H.I',
    inputSchema: {
      type: 'object',
      properties: {
        window: { type: 'string', description: 'Settlement window e.g. TODAY, LAST_HOUR, LAST_24H' },
        corridor: { type: 'string', description: 'Optional corridor filter e.g. ZA-NG, ZA-KE' }
      }
    }
  },
  {
    name: 'korenet.getPendingSettlements',
    description: 'Read pending settlement queue with aging buckets',
    inputSchema: {
      type: 'object',
      properties: {
        limit: { type: 'integer', description: 'Max records to return', default: 50 },
        corridor: { type: 'string', description: 'Optional corridor filter' }
      }
    }
  },
  {
    name: 'korenet.getReconciliationSummary',
    description: 'Read reconciliation state — matched, unmatched, exception counts',
    inputSchema: {
      type: 'object',
      properties: {
        date: { type: 'string', description: 'Date in YYYY-MM-DD format, defaults to today' }
      }
    }
  },
  {
    name: 'korenet.getExceptionSummary',
    description: 'Read exception queue — type, count, oldest exception per category',
    inputSchema: {
      type: 'object',
      properties: {
        severity: { type: 'string', enum: ['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'], default: 'ALL' }
      }
    }
  },
  {
    name: 'korenet.getSlaStatus',
    description: 'Read SLA compliance metrics — target vs actual settlement times',
    inputSchema: {
      type: 'object',
      properties: {
        window: { type: 'string', description: 'Time window: TODAY, LAST_7D, LAST_30D', default: 'TODAY' }
      }
    }
  }
];

function apiGet(path, correlationId) {
  return new Promise((resolve, reject) => {
    if (!KORENET_API_BASE_URL) {
      reject(new Error('KORENET_API_BASE_URL (or KORENET_API_URL) is not configured'));
      return;
    }
    const urlObj = new URL(`${KORENET_API_BASE_URL}${path}`);
    const mod = urlObj.protocol === 'https:' ? https : http;
    const headers = { Accept: 'application/json', 'x-correlation-id': correlationId };
    if (KORENET_API_TOKEN) headers.Authorization = `Bearer ${KORENET_API_TOKEN}`;
    const req = mod.request(
      {
        hostname: urlObj.hostname,
        port: urlObj.port || (urlObj.protocol === 'https:' ? 443 : 80),
        path: urlObj.pathname + urlObj.search,
        method: 'GET',
        headers,
        timeout: KORENET_API_TIMEOUT_MS
      },
      (res) => {
        let data = '';
        res.on('data', (chunk) => { data += chunk; });
        res.on('end', () => {
          if (res.statusCode < 200 || res.statusCode >= 300) {
            reject(new Error(`KoreNet API error ${res.statusCode} for ${path}: ${data.slice(0, 300)}`));
            return;
          }
          try {
            resolve(data ? JSON.parse(data) : {});
          } catch (_) {
            reject(new Error(`KoreNet API returned non-JSON for ${path}: ${data.slice(0, 200)}`));
          }
        });
      }
    );
    req.on('error', reject);
    req.on('timeout', () => { req.destroy(); reject(new Error(`KoreNet API timeout for ${path}`)); });
    req.end();
  });
}

async function handleToolCall(name, args) {
  const ts = new Date().toISOString();
  const correlationId = randomUUID().replace(/-/g, '').substring(0, 12).toUpperCase();

  switch (name) {
    case 'korenet.getSettlementTotals': {
      const params = new URLSearchParams();
      params.set('window', args.window || 'TODAY');
      if (args.corridor) params.set('corridor', args.corridor);
      const data = await apiGet(`/api/v1/korenet/settlement/totals?${params.toString()}`, correlationId);
      return { correlationId, timestamp: ts, window: args.window || 'TODAY', corridor: args.corridor || 'ALL', data };
    }
    case 'korenet.getPendingSettlements': {
      const params = new URLSearchParams();
      params.set('limit', String(args.limit || 50));
      if (args.corridor) params.set('corridor', args.corridor);
      const data = await apiGet(`/api/v1/korenet/settlement/pending?${params.toString()}`, correlationId);
      return { correlationId, timestamp: ts, data };
    }
    case 'korenet.getReconciliationSummary': {
      const date = args.date || ts.substring(0, 10);
      const data = await apiGet(`/api/v1/korenet/settlement/reconciliation?date=${encodeURIComponent(date)}`, correlationId);
      return { correlationId, timestamp: ts, date, data };
    }
    case 'korenet.getExceptionSummary': {
      const severity = args.severity || 'ALL';
      const data = await apiGet(`/api/v1/korenet/settlement/exceptions?severity=${encodeURIComponent(severity)}`, correlationId);
      return { correlationId, timestamp: ts, severity, data };
    }
    case 'korenet.getSlaStatus': {
      const window = args.window || 'TODAY';
      const data = await apiGet(`/api/v1/korenet/settlement/sla?window=${encodeURIComponent(window)}`, correlationId);
      return { correlationId, timestamp: ts, window, data };
    }
    default:
      throw new Error(`Unknown tool: ${name}`);
  }
}

function mcpDispatch(req) {
  const { method, params, id } = req;
  try {
    if (method === 'initialize') {
      return { jsonrpc:'2.0', id, result: {
        protocolVersion: '2024-11-05',
        capabilities: { tools: {} },
        serverInfo: { name: SERVER_NAME, version: SERVER_VERSION }
      }};
    }
    if (method === 'notifications/initialized') return null;
    if (method === 'tools/list') {
      return { jsonrpc:'2.0', id, result: { tools: TOOLS } };
    }
    if (method === 'tools/call') {
      return handleToolCall(params.name, params.arguments || {})
        .then((result) => ({ jsonrpc:'2.0', id, result: { content: [{ type:'text', text: JSON.stringify(result, null, 2) }] } }))
        .catch((e) => ({ jsonrpc:'2.0', id, error: { code:-32603, message: e.message } }));
    }
    if (method === 'ping') return { jsonrpc:'2.0', id, result: {} };
    return { jsonrpc:'2.0', id, error: { code:-32601, message:`Method not found: ${method}` } };
  } catch(e) {
    return { jsonrpc:'2.0', id, error: { code:-32603, message: e.message } };
  }
}

const server = http.createServer((req, res) => {
  const cors = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET,POST,OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type,Accept,Mcp-Session-Id'
  };

  if (req.method === 'OPTIONS') {
    res.writeHead(204, cors); res.end(); return;
  }
  if (req.url === '/health' || req.url === '/') {
    res.writeHead(200, { ...cors, 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ status:'healthy', server: SERVER_NAME, port: PORT, apiConfigured: !!KORENET_API_BASE_URL, timestamp: new Date().toISOString() }));
    return;
  }
  if (req.url === '/mcp' && req.method === 'POST') {
    let body = '';
    req.on('data', d => body += d);
    req.on('end', async () => {
      try {
        const msg = JSON.parse(body);
        const isArray = Array.isArray(msg);
        const dispatch = async (m) => {
          const out = mcpDispatch(m);
          return out && typeof out.then === 'function' ? await out : out;
        };
        const responses = (await Promise.all((isArray ? msg : [msg]).map(dispatch))).filter(Boolean);
        const out = isArray ? responses : responses[0];
        if (!out) { res.writeHead(204, cors); res.end(); return; }
        res.writeHead(200, { ...cors, 'Content-Type': 'application/json' });
        res.end(JSON.stringify(out));
      } catch(e) {
        res.writeHead(400, { ...cors, 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ jsonrpc:'2.0', id:null, error:{ code:-32700, message:'Parse error' } }));
      }
    });
    return;
  }
  res.writeHead(404, cors); res.end();
});

server.listen(PORT, '127.0.0.1', () => {
  console.log(JSON.stringify({ level:'INFO', server: SERVER_NAME, port: PORT, status:'STARTED', timestamp: new Date().toISOString() }));
});
server.on('error', e => {
  console.error(JSON.stringify({ level:'ERROR', server: SERVER_NAME, error: e.message, timestamp: new Date().toISOString() }));
  process.exit(1);
});
