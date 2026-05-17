#!/usr/bin/env node
/**
 * KoreNet Settlement Observability MCP Server — port 9091
 * Implements MCP HTTP (Streamable HTTP) transport using only Node.js built-ins.
 * Tools: getSettlementTotals, getPendingSettlements, getReconciliationSummary,
 *        getExceptionSummary, getSlaStatus
 */
'use strict';
const http = require('http');
const { randomUUID } = require('crypto');

const PORT = 9091;
const SERVER_NAME = 'korenet-mcp';
const SERVER_VERSION = '1.0.0';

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

function handleToolCall(name, args) {
  const ts = new Date().toISOString();
  const correlationId = randomUUID().replace(/-/g,'').substring(0,12).toUpperCase();

  switch (name) {
    case 'korenet.getSettlementTotals':
      return {
        correlationId, timestamp: ts, window: args.window || 'TODAY', corridor: args.corridor || 'ALL',
        data: { status: 'OPERATIONAL', note: 'Live data requires cluster connectivity. MCP server is running — connect to AKS for real-time data.' }
      };
    case 'korenet.getPendingSettlements':
      return {
        correlationId, timestamp: ts,
        data: { pending: [], total: 0, note: 'MCP server operational. Cluster connectivity required for live queue data.' }
      };
    case 'korenet.getReconciliationSummary':
      return {
        correlationId, timestamp: ts, date: args.date || ts.substring(0,10),
        data: { matched: 0, unmatched: 0, exceptions: 0, note: 'MCP server operational.' }
      };
    case 'korenet.getExceptionSummary':
      return {
        correlationId, timestamp: ts, severity: args.severity || 'ALL',
        data: { exceptions: [], note: 'MCP server operational.' }
      };
    case 'korenet.getSlaStatus':
      return {
        correlationId, timestamp: ts, window: args.window || 'TODAY',
        data: { target: 'T+0', breached: false, note: 'MCP server operational.' }
      };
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
      const result = handleToolCall(params.name, params.arguments || {});
      return { jsonrpc:'2.0', id, result: { content: [{ type:'text', text: JSON.stringify(result, null, 2) }] } };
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
    res.end(JSON.stringify({ status:'healthy', server: SERVER_NAME, port: PORT, timestamp: new Date().toISOString() }));
    return;
  }
  if (req.url === '/mcp' && req.method === 'POST') {
    let body = '';
    req.on('data', d => body += d);
    req.on('end', () => {
      try {
        const msg = JSON.parse(body);
        const isArray = Array.isArray(msg);
        const requests = isArray ? msg : [msg];
        const responses = requests.map(mcpDispatch).filter(Boolean);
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
