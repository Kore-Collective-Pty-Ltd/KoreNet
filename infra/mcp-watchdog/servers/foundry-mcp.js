#!/usr/bin/env node
'use strict';
const http = require('http');
const { randomUUID } = require('crypto');

const PORT = 9112;
const SERVER_NAME = 'foundry-mcp';
const FOUNDRY_ENDPOINT = process.env.AZURE_AI_FOUNDRY_ENDPOINT || process.env.AZURE_OPENAI_ENDPOINT || '';

const TOOLS = [
  { name: 'foundry.listModels', description: 'List Azure AI Foundry / OpenAI deployments', inputSchema: { type: 'object', properties: {} } },
  { name: 'foundry.invoke', description: 'Invoke a Foundry model deployment', inputSchema: { type: 'object', required: ['deployment', 'prompt'], properties: { deployment: { type: 'string' }, prompt: { type: 'string' }, correlationId: { type: 'string' } } } },
  { name: 'foundry.evalStatus', description: 'Query continuous eval status for an agent', inputSchema: { type: 'object', properties: { agentSlug: { type: 'string' } } } }
];

function handleToolCall(name, args) {
  const correlationId = args.correlationId || randomUUID().replace(/-/g, '').substring(0, 12).toUpperCase();
  return { correlationId, timestamp: new Date().toISOString(), tool: name, foundryConfigured: !!FOUNDRY_ENDPOINT, deployment: args.deployment, note: FOUNDRY_ENDPOINT ? 'Foundry endpoint configured' : 'Set AZURE_AI_FOUNDRY_ENDPOINT for live inference' };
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
    res.end(JSON.stringify({ status: 'healthy', server: SERVER_NAME, port: PORT, foundryConfigured: !!FOUNDRY_ENDPOINT, timestamp: new Date().toISOString() }));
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
