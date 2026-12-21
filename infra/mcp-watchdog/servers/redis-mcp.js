#!/usr/bin/env node
/**
 * KoreNet Redis MCP Server — port 9110
 * redis.get  — direct read-only RESP GET against REDIS_URL (TLS for rediss://).
 * redis.set / redis.publish — routed through the Fabric gateway
 *   (POST ${KORENET_API_URL}/internal/fabric/execute) to honour the
 *   "Fabric-first writes" policy (AGENTS.md). No direct mutating RESP.
 * Fails closed: missing REDIS_URL (reads) / unreachable Fabric (writes) → error.
 */
'use strict';
const http = require('http');
const https = require('https');
const net = require('net');
const tls = require('tls');
const { randomUUID } = require('crypto');

const PORT = 9110;
const SERVER_NAME = 'redis-mcp';
const SERVER_VERSION = '1.1.0';
const REDIS_URL = process.env.REDIS_URL || process.env.KORENET_REDIS_URL || '';
const API_BASE = (process.env.KORENET_API_URL || process.env.KORENET_API_BASE_URL || 'https://api.korenet.cloud').replace(/\/+$/, '');
const REDIS_TIMEOUT_MS = Number(process.env.REDIS_TIMEOUT_MS || 8000);

const TOOLS = [
  { name: 'redis.get', description: 'Read a cache key (read-only direct RESP)', inputSchema: { type: 'object', required: ['key'], properties: { key: { type: 'string' } } } },
  { name: 'redis.set', description: 'Write cache key via Fabric gateway policy', inputSchema: { type: 'object', required: ['key', 'value'], properties: { key: { type: 'string' }, value: { type: 'string' }, ttlSeconds: { type: 'integer' }, agentId: { type: 'string' } } } },
  { name: 'redis.publish', description: 'Publish to Redis pub/sub channel via Fabric gateway', inputSchema: { type: 'object', required: ['channel', 'message'], properties: { channel: { type: 'string' }, message: { type: 'string' }, agentId: { type: 'string' } } } }
];

// --- minimal RESP encoder/decoder over a single socket (read path only) ---
function encodeCommand(args) {
  let out = `*${args.length}\r\n`;
  for (const a of args) {
    const s = String(a);
    out += `$${Buffer.byteLength(s)}\r\n${s}\r\n`;
  }
  return out;
}

// Parse a single RESP reply from a buffer. Returns { value, rest } or null if incomplete.
function parseReply(buf) {
  if (buf.length === 0) return null;
  const type = String.fromCharCode(buf[0]);
  const nl = buf.indexOf('\r\n');
  if (nl === -1) return null;
  const header = buf.slice(1, nl).toString('utf8');
  if (type === '+') return { value: header, rest: buf.slice(nl + 2) };
  if (type === '-') return { value: new Error(header), rest: buf.slice(nl + 2) };
  if (type === ':') return { value: Number(header), rest: buf.slice(nl + 2) };
  if (type === '$') {
    const len = Number(header);
    if (len === -1) return { value: null, rest: buf.slice(nl + 2) };
    const start = nl + 2;
    if (buf.length < start + len + 2) return null;
    return { value: buf.slice(start, start + len).toString('utf8'), rest: buf.slice(start + len + 2) };
  }
  if (type === '*') {
    const count = Number(header);
    if (count === -1) return { value: null, rest: buf.slice(nl + 2) };
    let rest = buf.slice(nl + 2);
    const arr = [];
    for (let i = 0; i < count; i++) {
      const r = parseReply(rest);
      if (!r) return null;
      arr.push(r.value);
      rest = r.rest;
    }
    return { value: arr, rest };
  }
  return { value: buf.slice(nl + 2).toString('utf8'), rest: Buffer.alloc(0) };
}

function redisGet(key) {
  return new Promise((resolve, reject) => {
    if (!REDIS_URL) { reject(new Error('REDIS_URL (or KORENET_REDIS_URL) is not configured')); return; }
    let urlObj;
    try { urlObj = new URL(REDIS_URL); } catch (e) { reject(new Error(`Invalid REDIS_URL: ${e.message}`)); return; }
    const useTls = urlObj.protocol === 'rediss:';
    const port = Number(urlObj.port) || (useTls ? 6380 : 6379);
    const password = urlObj.password ? decodeURIComponent(urlObj.password) : (process.env.REDIS_PASSWORD || '');
    const username = urlObj.username ? decodeURIComponent(urlObj.username) : '';

    const commands = [];
    if (password) commands.push(username ? ['AUTH', username, password] : ['AUTH', password]);
    commands.push(['GET', key]);
    const expectedReplies = commands.length;

    const socket = useTls
      ? tls.connect({ host: urlObj.hostname, port, servername: urlObj.hostname }, onConnect)
      : net.connect({ host: urlObj.hostname, port }, onConnect);

    let buf = Buffer.alloc(0);
    const replies = [];
    let settled = false;
    const done = (err, val) => { if (settled) return; settled = true; try { socket.destroy(); } catch (_) {} err ? reject(err) : resolve(val); };

    socket.setTimeout(REDIS_TIMEOUT_MS, () => done(new Error('Redis connection timeout')));
    socket.on('error', (e) => done(e));
    socket.on('close', () => done(new Error('Redis connection closed before reply')));
    function onConnect() { socket.write(commands.map(encodeCommand).join('')); }
    socket.on('data', (chunk) => {
      buf = Buffer.concat([buf, chunk]);
      let r;
      while ((r = parseReply(buf)) !== null) {
        buf = r.rest;
        if (r.value instanceof Error) { done(r.value); return; }
        replies.push(r.value);
        if (replies.length === expectedReplies) { done(null, replies[replies.length - 1]); return; }
      }
    });
  });
}

// --- Fabric gateway write path (mutating ops must be Fabric-gated) ---
function fabricExecute(operation, payload, correlationId, agentId) {
  return new Promise((resolve, reject) => {
    const urlObj = new URL(`${API_BASE}/internal/fabric/execute`);
    const body = JSON.stringify({ operation, entityId: operation, payload, correlationId, agentId: agentId || 'redis-mcp', timestamp: new Date().toISOString() });
    const mod = urlObj.protocol === 'https:' ? https : http;
    const req = mod.request({
      hostname: urlObj.hostname, port: urlObj.port || (urlObj.protocol === 'https:' ? 443 : 80),
      path: urlObj.pathname, method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'Content-Length': Buffer.byteLength(body), 'x-correlation-id': correlationId },
      timeout: REDIS_TIMEOUT_MS
    }, (res) => {
      let data = '';
      res.on('data', (c) => { data += c; });
      res.on('end', () => {
        if (res.statusCode < 200 || res.statusCode >= 300) { reject(new Error(`Fabric gateway error ${res.statusCode}: ${data.slice(0, 300)}`)); return; }
        try { resolve(data ? JSON.parse(data) : {}); } catch (_) { resolve({ raw: data }); }
      });
    });
    req.on('error', reject);
    req.on('timeout', () => { req.destroy(); reject(new Error('Fabric gateway timeout')); });
    req.write(body); req.end();
  });
}

async function handleToolCall(name, args) {
  const correlationId = randomUUID().replace(/-/g, '').substring(0, 12).toUpperCase();
  const ts = new Date().toISOString();
  switch (name) {
    case 'redis.get': {
      if (!args.key) throw new Error('key is required');
      const value = await redisGet(args.key);
      return { correlationId, timestamp: ts, tool: name, key: args.key, value, found: value !== null };
    }
    case 'redis.set': {
      if (!args.key) throw new Error('key is required');
      if (args.value === undefined) throw new Error('value is required');
      const res = await fabricExecute('redis.set', { key: args.key, value: args.value, ttlSeconds: args.ttlSeconds }, correlationId, args.agentId);
      return { correlationId, timestamp: ts, tool: name, key: args.key, routedVia: 'fabric-gateway', fabricResponse: res };
    }
    case 'redis.publish': {
      if (!args.channel) throw new Error('channel is required');
      if (args.message === undefined) throw new Error('message is required');
      const res = await fabricExecute('redis.publish', { channel: args.channel, message: args.message }, correlationId, args.agentId);
      return { correlationId, timestamp: ts, tool: name, channel: args.channel, routedVia: 'fabric-gateway', fabricResponse: res };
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
    res.end(JSON.stringify({ status: 'healthy', server: SERVER_NAME, port: PORT, redisConfigured: !!REDIS_URL, timestamp: new Date().toISOString() }));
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
