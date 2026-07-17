#!/usr/bin/env node
/**
 * KoreNet Devin MCP Server — port 9111
 * devin.createSession / devin.getSession / devin.postMessage bridge to the
 * Devin API (https://api.devin.ai). Fails closed: without DEVIN_API_KEY or on a
 * non-2xx response the tool surfaces a real error instead of a canned "operational" note.
 */
'use strict';
const http = require('http');
const https = require('https');
const { randomUUID } = require('crypto');

const PORT = 9111;
const SERVER_NAME = 'devin-mcp';
const SERVER_VERSION = '1.1.0';
const DEVIN_API_URL = (process.env.DEVIN_API_URL || process.env.DEVIN_BASE_URL || 'https://api.devin.ai').replace(/\/+$/, '');
const DEVIN_API_KEY = process.env.DEVIN_API_KEY || process.env.DEVIN_TOKEN || '';
const DEVIN_TIMEOUT_MS = Number(process.env.DEVIN_TIMEOUT_MS || 20000);

const TOOLS = [
  { name: 'devin.createSession', description: 'Create a Devin engineering session', inputSchema: { type: 'object', required: ['task'], properties: { task: { type: 'string' }, repository: { type: 'string', default: 'Kore-Collective-Pty-Ltd/KoreNet' }, idempotent: { type: 'boolean' } } } },
  { name: 'devin.getSession', description: 'Get Devin session status', inputSchema: { type: 'object', required: ['sessionId'], properties: { sessionId: { type: 'string' } } } },
  { name: 'devin.postMessage', description: 'Send message to Devin session', inputSchema: { type: 'object', required: ['sessionId', 'message'], properties: { sessionId: { type: 'string' }, message: { type: 'string' } } } }
];

function devinRequest(method, path, body, correlationId) {
  return new Promise((resolve, reject) => {
    if (!DEVIN_API_KEY) { reject(new Error('DEVIN_API_KEY (or DEVIN_TOKEN) is not configured')); return; }
    const urlObj = new URL(`${DEVIN_API_URL}${path}`);
    const mod = urlObj.protocol === 'https:' ? https : http;
    const payload = body ? JSON.stringify(body) : null;
    const headers = { Accept: 'application/json', Authorization: `Bearer ${DEVIN_API_KEY}`, 'x-correlation-id': correlationId };
    if (payload) { headers['Content-Type'] = 'application/json'; headers['Content-Length'] = Buffer.byteLength(payload); }
    const req = mod.request({
      hostname: urlObj.hostname, port: urlObj.port || (urlObj.protocol === 'https:' ? 443 : 80),
      path: urlObj.pathname + urlObj.search, method, headers, timeout: DEVIN_TIMEOUT_MS
    }, (res) => {
      let data = '';
      res.on('data', (c) => { data += c; });
      res.on('end', () => {
        if (res.statusCode < 200 || res.statusCode >= 300) { reject(new Error(`Devin API error ${res.statusCode} for ${path}: ${data.slice(0, 300)}`)); return; }
        try { resolve(data ? JSON.parse(data) : {}); } catch (_) { resolve({ raw: data }); }
      });
    });
    req.on('error', reject);
    req.on('timeout', () => { req.destroy(); reject(new Error('Devin API timeout')); });
    if (payload) req.write(payload);
    req.end();
  });
}

async function handleToolCall(name, args) {
  const correlationId = randomUUID().replace(/-/g, '').substring(0, 12).toUpperCase();
  const ts = new Date().toISOString();
  switch (name) {
    case 'devin.createSession': {
      if (!args.task) throw new Error('task is required');
      const body = { prompt: args.task };
      if (args.idempotent !== undefined) body.idempotent = args.idempotent;
      const data = await devinRequest('POST', '/v1/sessions', body, correlationId);
      return { correlationId, timestamp: ts, tool: name, repository: args.repository || 'Kore-Collective-Pty-Ltd/KoreNet', session: data };
    }
    case 'devin.getSession': {
      if (!args.sessionId) throw new Error('sessionId is required');
      const data = await devinRequest('GET', `/v1/session/${encodeURIComponent(args.sessionId)}`, null, correlationId);
      return { correlationId, timestamp: ts, tool: name, sessionId: args.sessionId, session: data };
    }
    case 'devin.postMessage': {
      if (!args.sessionId) throw new Error('sessionId is required');
      if (!args.message) throw new Error('message is required');
      const data = await devinRequest('POST', `/v1/session/${encodeURIComponent(args.sessionId)}/message`, { message: args.message }, correlationId);
      return { correlationId, timestamp: ts, tool: name, sessionId: args.sessionId, result: data };
    }
    default:
      throw new Error(`Unknown tool: ${name}`);
  }
}

function mcpDispatch(req) {
  const { method, params, id } = req;
  try {
    if (method === 'initialize') return { jsonrpc: '2.0', id, result: { protocolVersion: '2024-11-05', capabilities: { tools: {} }, serverInfo: { name: SERVER_NAME, version: SERVER_VERSION } } };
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
    res.end(JSON.stringify({ status: 'healthy', server: SERVER_NAME, port: PORT, devinConfigured: !!DEVIN_API_KEY, timestamp: new Date().toISOString() }));
    return;
  }
  if (req.url === '/mcp' && req.method === 'POST') {
    let body = '';
    req.on('data', d => { body += d; });
    req.on('end', async () => {
      try {
        const msg = JSON.parse(body);
        const dispatch = async (m) => { const out = mcpDispatch(m); return out && typeof out.then === 'function' ? await out : out; };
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
