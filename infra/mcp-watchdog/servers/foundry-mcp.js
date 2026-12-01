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
const RAW_FOUNDRY_ENDPOINT = (process.env.AZURE_AI_FOUNDRY_ENDPOINT || process.env.AZURE_OPENAI_ENDPOINT || '').replace(/\/+$/, '');
const FOUNDRY_API_KEY = process.env.AZURE_AI_FOUNDRY_API_KEY || process.env.AZURE_OPENAI_API_KEY || '';
const FOUNDRY_API_VERSION = process.env.AZURE_OPENAI_API_VERSION || '';
const PROJECT_API_VERSION = process.env.AZURE_AI_PROJECT_API_VERSION || '';
const ENDPOINT_MODE_RAW = (process.env.FOUNDRY_ENDPOINT_MODE || process.env.AZURE_FOUNDRY_ENDPOINT_MODE || 'openai').trim().toLowerCase();
const ENDPOINT_MODE = ENDPOINT_MODE_RAW === 'openai' || ENDPOINT_MODE_RAW === 'project' ? ENDPOINT_MODE_RAW : null;
const DEFAULT_DEPLOYMENT = process.env.OPENAI_DEFAULT_DEPLOYMENT || process.env.AZURE_OPENAI_DEPLOYMENT || '';
const API_BASE = (process.env.KORENET_API_URL || process.env.KORENET_API_BASE_URL || 'https://api.korenet.cloud').replace(/\/+$/, '');
// Zero-trust bearer for KoreNet API calls (evalStatus). Same env chain as the
// watchdog: Key Vault JWT-API-KEY via KORENET_MCP_JWT/KORENET_API_TOKEN.
const KORENET_API_TOKEN =
  process.env.KORENET_MCP_JWT || process.env.KORENET_API_TOKEN || process.env.KORENET_BEARER_TOKEN || '';
// The /api/v1/fleet/* routes are gated by agent_plugin_auth: the registered
// M365 plugin key (cluster secret korenet-agent-auth-key, surfaced locally as
// KORENET_AGENT_AUTH_KEY) is the intended credential for agent/MCP callers and
// passes the zero-trust gate that rejects the fleet JWT on this namespace.
const KORENET_AGENT_AUTH_KEY = process.env.KORENET_AGENT_AUTH_KEY || '';
const FOUNDRY_TIMEOUT_MS = Number(process.env.FOUNDRY_TIMEOUT_MS || 30000);

function endpointCandidates(rawEndpoint) {
  if (!rawEndpoint) return [];
  return [rawEndpoint.replace(/\/+$/, '')];
}

const FOUNDRY_ENDPOINT_CANDIDATES = endpointCandidates(RAW_FOUNDRY_ENDPOINT);

const TOOLS = [
  { name: 'foundry.listModels', description: 'List Azure AI Foundry / OpenAI deployments', inputSchema: { type: 'object', properties: {} } },
  { name: 'foundry.invoke', description: 'Invoke a Foundry model deployment (chat completion)', inputSchema: { type: 'object', required: ['prompt'], properties: { deployment: { type: 'string' }, prompt: { type: 'string' }, maxTokens: { type: 'integer' }, temperature: { type: 'number' }, correlationId: { type: 'string' } } } },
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
  if (!FOUNDRY_ENDPOINT_CANDIDATES.length) throw new Error('AZURE_AI_FOUNDRY_ENDPOINT (or AZURE_OPENAI_ENDPOINT) is not configured');
  if (!FOUNDRY_API_KEY) throw new Error('AZURE_AI_FOUNDRY_API_KEY (or AZURE_OPENAI_API_KEY) is not configured');
  if (!ENDPOINT_MODE) throw new Error('FOUNDRY_ENDPOINT_MODE must be set to either "openai" or "project"');

  const endpoint = FOUNDRY_ENDPOINT_CANDIDATES[0];
  if (/^REPLACE_WITH_|^<.+>$/i.test(endpoint)) {
    throw new Error('AZURE_AI_FOUNDRY_ENDPOINT/AZURE_OPENAI_ENDPOINT contains placeholder text and must be set to a real URL');
  }

  let parsed;
  try {
    parsed = new URL(endpoint);
  } catch (_) {
    throw new Error('AZURE_AI_FOUNDRY_ENDPOINT/AZURE_OPENAI_ENDPOINT must be a valid absolute URL');
  }

  if (!/^https?:$/.test(parsed.protocol)) {
    throw new Error('AZURE_AI_FOUNDRY_ENDPOINT/AZURE_OPENAI_ENDPOINT must use http or https');
  }

  if (ENDPOINT_MODE === 'openai') {
    if (!FOUNDRY_API_VERSION) throw new Error('AZURE_OPENAI_API_VERSION is not configured');
    if (/\/api\/projects\//i.test(parsed.pathname)) {
      throw new Error('Project-scoped endpoint detected while FOUNDRY_ENDPOINT_MODE=openai. Use an Azure OpenAI resource endpoint (for example: https://<resource>.openai.azure.com), or switch to FOUNDRY_ENDPOINT_MODE=project.');
    }
  }

  if (ENDPOINT_MODE === 'project') {
    if (!PROJECT_API_VERSION) throw new Error('AZURE_AI_PROJECT_API_VERSION is not configured');
    if (!/\/api\/projects\//i.test(parsed.pathname)) {
      throw new Error('Project mode requires a project-scoped endpoint (for example: https://<host>/api/projects/<project-name>).');
    }
  }
}

function extractResponseText(data) {
  if (!data) return null;
  if (typeof data.output_text === 'string' && data.output_text.length) return data.output_text;
  const output = Array.isArray(data.output) ? data.output : [];
  for (const item of output) {
    const content = Array.isArray(item && item.content) ? item.content : [];
    for (const c of content) {
      if (typeof c?.text === 'string' && c.text.length) return c.text;
    }
  }
  return null;
}

async function requestFoundry(buildPathForVersion, headers, body, correlationId) {
  const endpoint = FOUNDRY_ENDPOINT_CANDIDATES[0];
  const apiVersion = ENDPOINT_MODE === 'project' ? PROJECT_API_VERSION : FOUNDRY_API_VERSION;
  const fullUrl = `${endpoint}${buildPathForVersion(apiVersion)}`;
  return await request(body ? 'POST' : 'GET', fullUrl, headers, body, correlationId);
}

async function handleToolCall(name, args) {
  const correlationId = args.correlationId || randomUUID().replace(/-/g, '').substring(0, 12).toUpperCase();
  const ts = new Date().toISOString();
  switch (name) {
    case 'foundry.listModels': {
      requireFoundry();
      const data = await requestFoundry(
        (apiVersion) => ENDPOINT_MODE === 'project'
          ? `/models?api-version=${encodeURIComponent(apiVersion)}`
          : `/openai/deployments?api-version=${encodeURIComponent(apiVersion)}`,
        { 'api-key': FOUNDRY_API_KEY },
        null,
        correlationId
      );
      return { correlationId, timestamp: ts, tool: name, deployments: data, api: ENDPOINT_MODE === 'project' ? 'project-models' : 'openai-deployments', mode: ENDPOINT_MODE };
    }
    case 'foundry.invoke': {
      requireFoundry();
      if (!args.prompt) throw new Error('prompt is required');
      const deployment = args.deployment || DEFAULT_DEPLOYMENT;
      if (!deployment) throw new Error('deployment is required (or OPENAI_DEFAULT_DEPLOYMENT/AZURE_OPENAI_DEPLOYMENT must be set)');

      const isProjectMode = ENDPOINT_MODE === 'project';
      const chatBody = isProjectMode
        ? {
            model: deployment,
            messages: [{ role: 'user', content: args.prompt }],
            max_tokens: args.maxTokens || 800,
            temperature: args.temperature !== undefined ? args.temperature : 0.2,
            user: correlationId
          }
        : {
            messages: [{ role: 'user', content: args.prompt }],
            max_tokens: args.maxTokens || 800,
            temperature: args.temperature !== undefined ? args.temperature : 0.2,
            user: correlationId
          };

      const data = await requestFoundry(
        (apiVersion) => isProjectMode
          ? `/models/chat/completions?api-version=${encodeURIComponent(apiVersion)}`
          : `/openai/deployments/${encodeURIComponent(deployment)}/chat/completions?api-version=${encodeURIComponent(apiVersion)}`,
        { 'api-key': FOUNDRY_API_KEY },
        chatBody,
        correlationId
      );
      const choice = (data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content) || null;
      return { correlationId, timestamp: ts, tool: name, deployment, output: choice, usage: data.usage || null, api: isProjectMode ? 'project-chat-completions' : 'chat-completions', mode: ENDPOINT_MODE };
    }
    case 'foundry.evalStatus': {
      if (!args.agentSlug) throw new Error('agentSlug is required');
      const headers = {};
      const evalToken = KORENET_AGENT_AUTH_KEY || KORENET_API_TOKEN;
      if (evalToken) headers.Authorization = `Bearer ${evalToken}`;
      const data = await request('GET', `${API_BASE}/api/v1/fleet/agents/${encodeURIComponent(args.agentSlug)}/status`, headers, null, correlationId);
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
    res.end(JSON.stringify({ status: 'healthy', server: SERVER_NAME, port: PORT, endpointMode: ENDPOINT_MODE || 'invalid', foundryConfigured: !!(FOUNDRY_ENDPOINT_CANDIDATES.length && FOUNDRY_API_KEY && ((ENDPOINT_MODE === 'project' && PROJECT_API_VERSION) || (ENDPOINT_MODE === 'openai' && FOUNDRY_API_VERSION))), defaultDeployment: DEFAULT_DEPLOYMENT || null, endpointCandidates: FOUNDRY_ENDPOINT_CANDIDATES.length, openAiApiVersion: FOUNDRY_API_VERSION || null, projectApiVersion: PROJECT_API_VERSION || null, timestamp: new Date().toISOString() }));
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
