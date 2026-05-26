#!/usr/bin/env node
'use strict';
const http = require('http');
const https = require('https');
const { randomUUID } = require('crypto');

const PORT = 9111;
const SERVER_NAME = 'devin-mcp';
const DEVIN_API_URL = process.env.DEVIN_API_URL || process.env.DEVIN_BASE_URL || 'https://api.devin.ai';

const TOOLS = [
  { name: 'devin.createSession', description: 'Create a Devin engineering session', inputSchema: { type: 'object', properties: { task: { type: 'string' }, repository: { type: 'string', default: 'Kore-Collective-Pty-Ltd/KoreNet' } } } },
  { name: 'devin.getSession', description: 'Get Devin session status', inputSchema: { type: 'object', required: ['sessionId'], properties: { sessionId: { type: 'string' } } } },
  { name: 'devin.postMessage', description: 'Send message to Devin session', inputSchema: { type: 'object', required: ['sessionId', 'message'], properties: { sessionId: { type: 'string' }, message: { type: 'string' } } } }
];

function handleToolCall(name, args) {
  const correlationId = randomUUID().replace(/-/g, '').substring(0, 12).toUpperCase();
  const apiKey = process.env.DEVIN_API_KEY || process.env.DEVIN_TOKEN;
  if (!apiKey) {
    return { correlationId, timestamp: new Date().toISOString(), tool: name, configured: false, note: 'Set DEVIN_API_KEY for live Devin integration' };
  }
  return { correlationId, timestamp: new Date().toISOString(), tool: name, configured: true, endpoint: DEVIN_API_URL, note: 'Devin MCP bridge operational � wire HTTP calls to Devin API in cluster' };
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
    res.end(JSON.stringify({ status: 'healthy', server: SERVER_NAME, port: PORT, devinConfigured: !!(process.env.DEVIN_API_KEY || process.env.DEVIN_TOKEN), timestamp: new Date().toISOString() }));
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
