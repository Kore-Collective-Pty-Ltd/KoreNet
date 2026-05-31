#!/usr/bin/env node
/**
 * KoreNet Azure AI Foundry MCP Server — port 9112
 * foundry.listModels — list Azure OpenAI / Foundry deployments.
 * foundry.invoke     — invoke a deployment (chat completions).
 * foundry.evalStatus — read an agent's continuous-eval/status from the KoreNet API.
 * Fails closed: missing endpoint/key or non-2xx response → real error, no canned data.
 */
'use strict';
const http = require('http');
const https = require('https');
const { randomUUID } = require('crypto');

const PORT = 9112;
const SERVER_NAME = 'foundry-mcp';
const SERVER_VERSION = '1.1.0';
const FOUNDRY_ENDPOINT = (process.env.AZURE_AI_FOUNDRY_ENDPOINT || process.env.AZURE_OPENAI_ENDPOINT || '').replace(/\/+$/, '');
const FOUNDRY_API_KEY = process.env.AZURE_AI_FOUNDRY_API_KEY || process.env.AZURE_OPENAI_API_KEY || '';
const FOUNDRY_API_VERSION = process.env.AZURE_OPENAI_API_VERSION || '2024-06-01';
const API_BASE = (process.env.KORENET_API_URL || process.env.KORENET_API_BASE_URL || 'https://api.korenet.cloud').replace(/\/+$/, '');
const FOUNDRY_TIMEOUT_MS = Number(process.env.FOUNDRY_TIMEOUT_MS || 30000);

const TOOLS = [
  { name: 'foundry.listModels', description: 'List Azure AI Foundry / OpenAI deployments', inputSchema: { type: 'object', properties: {} } },
  { name: 'foundry.invoke', description: 'Invoke a Foundry model deployment (chat completion)', inputSchema: { type: 'object', required: ['deployment', 'prompt'], properties: { deployment: { type: 'string' }, prompt: { type: 'string' }, maxTokens: { type: 'integer' }, temperature: { type: 'number' }, correlationId: { type: 'string' } } } },
  { name: 'foundry.evalStatus', description: 'Query continuous eval / status for an agent (KoreNet fleet)', inputSchema: { type: 'object', required: ['agentSlug'], properties: { agentSlug: { type: 'string' } } } }
];

function request(method, fullUrl, headers, body, correlationId) {
  return new Promise((resolve, reject) => {
    const urlObj = new URL(fullUrl);
    const mod = urlObj.protocol === 'https:' ? https : http;
    const payload = body ? JSON.stringify(body) : null;
    const h = { Accept: 'application/json', 'x-correlation-id': correlationId, ...headers };
    if (payload) { h['Content-Type'] = 'application/json'; h['Content-Length'] = Buffer.byteLength(payload); }
    const req = mod.request({
      hostname: urlObj.hostname, port: urlObj.port || (urlObj.protocol === 'https:' ? 443 : 80),
      path: urlObj.pathname + urlObj.search, method, headers: h, timeout: FOUNDRY_TIMEOUT_MS
    }, (res) => {
      let data = '';
      res.on('data', (c) => { data += c; });
      res.on('end', () => {
        if (res.statusCode < 200 || res.statusCode >= 300) { reject(new Error(`Foundry API error ${res.statusCode} for ${urlObj.pathname}: ${data.slice(0, 300)}`)); return; }
        try { resolve(data ? JSON.parse(data) : {}); } catch (_) { reject(new Error(`Foundry API returned non-JSON: ${data.slice(0, 200)}`)); }
      });
    });
    req.on('error', reject);
    req.on('timeout', () => { req.destroy(); reject(new Error('Foundry API timeout')); });
    if (payload) req.write(payload);
    req.end();
  });
}

function requireFoundry() {
  if (!FOUNDRY_ENDPOINT) throw new Error('AZURE_AI_FOUNDRY_ENDPOINT (or AZURE_OPENAI_ENDPOINT) is not configured');
  if (!FOUNDRY_API_KEY) throw new Error('AZURE_AI_FOUNDRY_API_KEY (or AZURE_OPENAI_API_KEY) is not configured');
}

async function handleToolCall(name, args) {
  const correlationId = args.correlationId || randomUUID().replace(/-/g, '').substring(0, 12).toUpperCase();
  const ts = new Date().toISOString();
  switch (name) {
    case 'foundry.listModels': {
      requireFoundry();
      const data = await request('GET', `${FOUNDRY_ENDPOINT}/openai/deployments?api-version=${encodeURIComponent(FOUNDRY_API_VERSION)}`, { 'api-key': FOUNDRY_API_KEY }, null, correlationId);
      return { correlationId, timestamp: ts, tool: name, deployments: data };
    }
    case 'foundry.invoke': {
      requireFoundry();
      if (!args.deployment) throw new Error('deployment is required');
      if (!args.prompt) throw new Error('prompt is required');
      const url = `${FOUNDRY_ENDPOINT}/openai/deployments/${encodeURIComponent(args.deployment)}/chat/completions?api-version=${encodeURIComponent(FOUNDRY_API_VERSION)}`;
      const body = {
        messages: [{ role: 'user', content: args.prompt }],
        max_tokens: args.maxTokens || 800,
        temperature: args.temperature !== undefined ? args.temperature : 0.2,
        user: correlationId
      };
      const data = await request('POST', url, { 'api-key': FOUNDRY_API_KEY }, body, correlationId);
      const choice = (data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content) || null;
      return { correlationId, timestamp: ts, tool: name, deployment: args.deployment, output: choice, usage: data.usage || null };
    }
    case 'foundry.evalStatus': {
      if (!args.agentSlug) throw new Error('agentSlug is required');
      const data = await request('GET', `${API_BASE}/api/v1/fleet/agents/${encodeURIComponent(args.agentSlug)}/status`, {}, null, correlationId);
      return { correlationId, timestamp: ts, tool: name, agentSlug: args.agentSlug, status: data };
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
    res.end(JSON.stringify({ status: 'healthy', server: SERVER_NAME, port: PORT, foundryConfigured: !!(FOUNDRY_ENDPOINT && FOUNDRY_API_KEY), timestamp: new Date().toISOString() }));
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
