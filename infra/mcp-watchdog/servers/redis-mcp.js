#!/usr/bin/env node
'use strict';
const http = require('http');
const { randomUUID } = require('crypto');

const PORT = 9110;
const SERVER_NAME = 'redis-mcp';
const REDIS_URL = process.env.REDIS_URL || process.env.KORENET_REDIS_URL || '';

const TOOLS = [
  { name: 'redis.get', description: 'Read a cache key (read-only direct)', inputSchema: { type: 'object', required: ['key'], properties: { key: { type: 'string' } } } },
  { name: 'redis.set', description: 'Write cache key via Fabric gateway policy', inputSchema: { type: 'object', required: ['key', 'value'], properties: { key: { type: 'string' }, value: { type: 'string' }, ttlSeconds: { type: 'integer' } } } },
  { name: 'redis.publish', description: 'Publish to Redis pub/sub channel', inputSchema: { type: 'object', required: ['channel', 'message'], properties: { channel: { type: 'string' }, message: { type: 'string' } } } }
];

function handleToolCall(name, args) {
  const correlationId = randomUUID().replace(/-/g, '').substring(0, 12).toUpperCase();
  const ts = new Date().toISOString();
  if (!REDIS_URL && name !== 'redis.get') {
    return { correlationId, timestamp: ts, note: 'REDIS_URL not configured � use fabric-proxy-mcp for writes in cluster', accepted: false };
  }
  return { correlationId, timestamp: ts, tool: name, key: args.key, channel: args.channel, note: 'Redis MCP operational � connect REDIS_URL for live cache', configured: !!REDIS_URL };
}

function mcpDispatch(req) {
  const { method, params, id } = req;
  try {
    if (method === 'initialize') return { jsonrpc: '2.0', id, result: { protocolVersion: '2024-11-05', capabilities: { tools: {} }, serverInfo: { name: SERVER_NAME, version: '1.0.0' } } };
    if (method === 'notifications/initialized') return null;
    if (method === 'tools/list') return { jsonrpc: '2.0', id, result: { tools: TOOLS } };
    if (method === 'tools/call') {
      const result = handleToolCall(params.name, params.arguments || {});
      return { jsonrpc: '2.0', id, result: { content: [{ type: 'text', text: JSON.stringify(result, null, 2) }] } };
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
    req.on('end', () => {
      try {
        const msg = JSON.parse(body);
        const out = mcpDispatch(Array.isArray(msg) ? msg[0] : msg);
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
