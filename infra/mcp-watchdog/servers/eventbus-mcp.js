#!/usr/bin/env node
/**
 * KoreNet EventBus MCP Server — port 9092
 * Publishes audit/alert events to the KoreNet error-event API (which fans out to
 * the Azure Service Bus topics). Fails closed: the tool only reports
 * published:true after the API confirms a 2xx; a connectivity error or non-2xx
 * status surfaces as a real error instead of an unconditional success.
 * Tools: eventbus.publish
 */
'use strict';
const http = require('http');
const https = require('https');
const { randomUUID } = require('crypto');

const PORT = 9092;
const SERVER_NAME = 'eventbus-mcp';
const SERVER_VERSION = '1.1.0';
const API_BASE = (process.env.KORENET_API_URL || process.env.KORENET_API_BASE_URL || 'https://api.korenet.cloud').replace(/\/+$/, '');
const EVENTBUS_TIMEOUT_MS = Number(process.env.EVENTBUS_TIMEOUT_MS || 8000);
// Same zero-trust bearer the watchdog uses for this API (Key Vault JWT-API-KEY
// via KORENET_MCP_JWT/KORENET_API_TOKEN/KORENET_BEARER_TOKEN). Without it the
// events endpoint returns 403 "Access denied by zero-trust policy".
const KORENET_API_TOKEN =
  process.env.KORENET_MCP_JWT || process.env.KORENET_API_TOKEN || process.env.KORENET_BEARER_TOKEN || '';

const TOPICS = ['korenet-payment-errors','korenet-settlement-errors','korenet-compliance-errors','korenet-infrastructure-errors','korenet-vault-errors'];

const TOOLS = [
  {
    name: 'eventbus.publish',
    description: 'Publish a structured audit or alert event to the KoreNet Azure Service Bus topic',
    inputSchema: {
      type: 'object',
      required: ['topic', 'severity', 'errorCode', 'message'],
      properties: {
        topic: { type: 'string', enum: TOPICS, description: 'Target Service Bus topic' },
        severity: { type: 'string', enum: ['CRITICAL','HIGH','MEDIUM','LOW'], description: 'Event severity' },
        errorCode: { type: 'string', description: 'Structured error code e.g. MCP_SERVER_DOWN_KORENET' },
        message: { type: 'string', description: 'Human-readable event message' },
        correlationId: { type: 'string', description: 'Correlation ID (generated if omitted)' },
        source: { type: 'string', description: 'Source system e.g. mcp-eventbus', default: 'mcp-eventbus' },
        context: { type: 'object', description: 'Additional key-value context' }
      }
    }
  }
];

function apiPost(path, body, correlationId) {
  return new Promise((resolve, reject) => {
    const urlObj = new URL(`${API_BASE}${path}`);
    const mod = urlObj.protocol === 'https:' ? https : http;
    const payload = JSON.stringify(body);
    const headers = { 'Content-Type': 'application/json', Accept: 'application/json', 'Content-Length': Buffer.byteLength(payload), 'x-correlation-id': correlationId };
    if (KORENET_API_TOKEN) headers.Authorization = `Bearer ${KORENET_API_TOKEN}`;
    const req = mod.request({
      hostname: urlObj.hostname, port: urlObj.port || (urlObj.protocol === 'https:' ? 443 : 80),
      path: urlObj.pathname, method: 'POST',
      headers,
      timeout: EVENTBUS_TIMEOUT_MS
    }, (res) => {
      let data = '';
      res.on('data', (c) => { data += c; });
      res.on('end', () => {
        if (res.statusCode < 200 || res.statusCode >= 300) { reject(new Error(`EventBus API error ${res.statusCode} for ${path}: ${data.slice(0, 300)}`)); return; }
        try { resolve(data ? JSON.parse(data) : {}); } catch (_) { resolve({ raw: data }); }
      });
    });
    req.on('error', reject);
    req.on('timeout', () => { req.destroy(); reject(new Error('EventBus API timeout')); });
    req.write(payload); req.end();
  });
}

async function publishEvent(args) {
  if (!args.topic) throw new Error('topic is required');
  if (!TOPICS.includes(args.topic)) throw new Error(`Unknown topic: ${args.topic}`);
  if (!args.severity) throw new Error('severity is required');
  if (!args.errorCode) throw new Error('errorCode is required');
  if (!args.message) throw new Error('message is required');

  const correlationId = args.correlationId || randomUUID().replace(/-/g,'').substring(0,12).toUpperCase();
  const ts = new Date().toISOString();
  const event = {
    correlationId,
    severity: args.severity,
    topic: args.topic,
    source: args.source || 'mcp-eventbus',
    timestamp: ts,
    error: { code: args.errorCode, message: args.message, category: args.topic.replace('korenet-','').replace('-errors','') },
    context: args.context || {}
  };

  // Structured log (always)
  console.log(JSON.stringify({ level: args.severity, ...event }));

  // Publish to the KoreNet error-event API and surface the real outcome.
  const apiResponse = await apiPost('/api/v1/events/error', event, correlationId);
  return { correlationId, topic: args.topic, severity: args.severity, published: true, apiResponse, timestamp: ts };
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
    if (method === 'tools/list') return { jsonrpc:'2.0', id, result: { tools: TOOLS } };
    if (method === 'tools/call') {
      if (params.name !== 'eventbus.publish') {
        return { jsonrpc:'2.0', id, error: { code:-32601, message:`Unknown tool: ${params.name}` } };
      }
      return publishEvent(params.arguments || {})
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
  const cors = { 'Access-Control-Allow-Origin':'*','Access-Control-Allow-Methods':'GET,POST,OPTIONS','Access-Control-Allow-Headers':'Content-Type,Accept,Mcp-Session-Id' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); res.end(); return; }
  if (req.url === '/health' || req.url === '/') {
    res.writeHead(200, { ...cors, 'Content-Type':'application/json' });
    res.end(JSON.stringify({ status:'healthy', server: SERVER_NAME, port: PORT, timestamp: new Date().toISOString() }));
    return;
  }
  if (req.url === '/mcp' && req.method === 'POST') {
    let body = '';
    req.on('data', d => body += d);
    req.on('end', async () => {
      try {
        const msg = JSON.parse(body);
        const isArray = Array.isArray(msg);
        const dispatch = async (m) => { const out = mcpDispatch(m); return out && typeof out.then === 'function' ? await out : out; };
        const responses = (await Promise.all((isArray ? msg : [msg]).map(dispatch))).filter(Boolean);
        const out = isArray ? responses : responses[0];
        if (!out) { res.writeHead(204, cors); res.end(); return; }
        res.writeHead(200, { ...cors, 'Content-Type':'application/json' });
        res.end(JSON.stringify(out));
      } catch(e) {
        res.writeHead(400, { ...cors, 'Content-Type':'application/json' });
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
