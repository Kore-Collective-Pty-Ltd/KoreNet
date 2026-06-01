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
const FOUNDRY_API_VERSION = process.env.AZURE_OPENAI_API_VERSION || '2025-04-01-preview';
const FOUNDRY_API_VERSIONS = [
  FOUNDRY_API_VERSION,
  ...(process.env.AZURE_OPENAI_API_VERSIONS || '').split(',').map(v => v.trim()).filter(Boolean),
  '2025-04-01-preview',
  '2024-10-21',
  '2024-06-01'
].filter((v, i, arr) => arr.indexOf(v) === i);
const PROJECT_API_VERSIONS = [
  '',
  ...(process.env.AZURE_AI_PROJECT_API_VERSIONS || '').split(',').map(v => v.trim()).filter(Boolean),
  '2024-05-01-preview',
  '2024-10-21'
].filter((v, i, arr) => arr.indexOf(v) === i);
const DEFAULT_DEPLOYMENT = process.env.OPENAI_DEFAULT_DEPLOYMENT || process.env.AZURE_OPENAI_DEPLOYMENT || 'gpt-5.4-pro';
const API_BASE = (process.env.KORENET_API_URL || process.env.KORENET_API_BASE_URL || 'https://api.korenet.cloud').replace(/\/+$/, '');
const FOUNDRY_TIMEOUT_MS = Number(process.env.FOUNDRY_TIMEOUT_MS || 30000);

function endpointCandidates(rawEndpoint) {
  if (!rawEndpoint) return [];
  const candidates = [rawEndpoint.replace(/\/+$/, '')];
  try {
    const u = new URL(rawEndpoint);
    if (/\/api\/projects\//i.test(u.pathname)) {
      candidates.push(`${u.protocol}//${u.host}`);
    }
  } catch (_) {
    // ignore parse errors; raw endpoint will still be tried
  }
  return candidates.filter((v, i, arr) => arr.indexOf(v) === i);
}

const FOUNDRY_ENDPOINT_CANDIDATES = endpointCandidates(RAW_FOUNDRY_ENDPOINT);
const PROJECT_ENDPOINT_CANDIDATES = FOUNDRY_ENDPOINT_CANDIDATES.filter(e => /\/api\/projects\//i.test(e));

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

async function requestWithEndpointAndApiVersionFallback(buildPathForVersion, headers, body, correlationId) {
  let lastErr = null;
  for (const endpoint of FOUNDRY_ENDPOINT_CANDIDATES) {
    for (const apiVersion of FOUNDRY_API_VERSIONS) {
      try {
        const fullUrl = `${endpoint}${buildPathForVersion(apiVersion)}`;
        return await request(body ? 'POST' : 'GET', fullUrl, headers, body, correlationId);
      } catch (err) {
        lastErr = err;
        const msg = String(err && err.message || '');
        if (!/API version not supported|UnsupportedApiVersion|invalid api-version|Invalid URL/i.test(msg)) {
          throw err;
        }
      }
    }
  }

  throw new Error(`All endpoint/version combinations failed. Endpoints: ${FOUNDRY_ENDPOINT_CANDIDATES.join(', ')}. API versions: ${FOUNDRY_API_VERSIONS.join(', ')}. Last error: ${lastErr ? lastErr.message : 'unknown'}`);
}

async function requestWithProjectEndpointFallback(buildPathForVersion, headers, body, correlationId) {
  let lastErr = null;
  for (const endpoint of PROJECT_ENDPOINT_CANDIDATES) {
    for (const apiVersion of PROJECT_API_VERSIONS) {
      try {
        const fullUrl = `${endpoint}${buildPathForVersion(apiVersion)}`;
        return await request(body ? 'POST' : 'GET', fullUrl, headers, body, correlationId);
      } catch (err) {
        lastErr = err;
      }
    }
  }

  throw lastErr || new Error('Project endpoint fallback failed');
}

async function handleToolCall(name, args) {
  const correlationId = args.correlationId || randomUUID().replace(/-/g, '').substring(0, 12).toUpperCase();
  const ts = new Date().toISOString();
  switch (name) {
    case 'foundry.listModels': {
      requireFoundry();
      try {
        const data = await requestWithEndpointAndApiVersionFallback(
          (apiVersion) => `/openai/deployments?api-version=${encodeURIComponent(apiVersion)}`,
          { 'api-key': FOUNDRY_API_KEY },
          null,
          correlationId
        );
        return { correlationId, timestamp: ts, tool: name, deployments: data, api: 'openai-deployments' };
      } catch (openAiErr) {
        if (!PROJECT_ENDPOINT_CANDIDATES.length) throw openAiErr;
        const projectData = await requestWithProjectEndpointFallback(
          (apiVersion) => apiVersion ? `/models?api-version=${encodeURIComponent(apiVersion)}` : '/models',
          { 'api-key': FOUNDRY_API_KEY },
          null,
          correlationId
        );
        return { correlationId, timestamp: ts, tool: name, deployments: projectData, api: 'project-models' };
      }
    }
    case 'foundry.invoke': {
      requireFoundry();
      if (!args.prompt) throw new Error('prompt is required');
      const deployment = args.deployment || DEFAULT_DEPLOYMENT;
      if (!deployment) throw new Error('deployment is required (or OPENAI_DEFAULT_DEPLOYMENT/AZURE_OPENAI_DEPLOYMENT must be set)');
      const chatBody = {
        messages: [{ role: 'user', content: args.prompt }],
        max_tokens: args.maxTokens || 800,
        temperature: args.temperature !== undefined ? args.temperature : 0.2,
        user: correlationId
      };
      try {
        const data = await requestWithEndpointAndApiVersionFallback(
          (apiVersion) => `/openai/deployments/${encodeURIComponent(deployment)}/chat/completions?api-version=${encodeURIComponent(apiVersion)}`,
          { 'api-key': FOUNDRY_API_KEY },
          chatBody,
          correlationId
        );
        const choice = (data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content) || null;
        return { correlationId, timestamp: ts, tool: name, deployment, output: choice, usage: data.usage || null, api: 'chat-completions' };
      } catch (chatErr) {
        const chatMsg = String(chatErr && chatErr.message || '');
        if (!/unsupported|operation is unsupported/i.test(chatMsg)) {
          throw chatErr;
        }

        try {
          const responsesBody = {
            input: args.prompt,
            max_output_tokens: args.maxTokens || 800,
            temperature: args.temperature !== undefined ? args.temperature : 0.2,
            user: correlationId
          };

          const responsesData = await requestWithEndpointAndApiVersionFallback(
            (apiVersion) => `/openai/deployments/${encodeURIComponent(deployment)}/responses?api-version=${encodeURIComponent(apiVersion)}`,
            { 'api-key': FOUNDRY_API_KEY },
            responsesBody,
            correlationId
          );
          const output = extractResponseText(responsesData);
          return { correlationId, timestamp: ts, tool: name, deployment, output, usage: responsesData.usage || null, api: 'responses' };
        } catch (responsesErr) {
          if (!PROJECT_ENDPOINT_CANDIDATES.length) throw responsesErr;

          const projectBody = {
            model: deployment,
            messages: [{ role: 'user', content: args.prompt }],
            max_tokens: args.maxTokens || 800,
            temperature: args.temperature !== undefined ? args.temperature : 0.2,
            user: correlationId
          };

          const projectData = await requestWithProjectEndpointFallback(
            (apiVersion) => apiVersion ? `/models/chat/completions?api-version=${encodeURIComponent(apiVersion)}` : '/models/chat/completions',
            { 'api-key': FOUNDRY_API_KEY },
            projectBody,
            correlationId
          );
          const output = (projectData.choices && projectData.choices[0] && projectData.choices[0].message && projectData.choices[0].message.content) || null;
          return { correlationId, timestamp: ts, tool: name, deployment, output, usage: projectData.usage || null, api: 'project-model-chat' };
        }
      }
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
    res.end(JSON.stringify({ status: 'healthy', server: SERVER_NAME, port: PORT, foundryConfigured: !!(FOUNDRY_ENDPOINT_CANDIDATES.length && FOUNDRY_API_KEY), defaultDeployment: DEFAULT_DEPLOYMENT, endpointCandidates: FOUNDRY_ENDPOINT_CANDIDATES.length, projectEndpointCandidates: PROJECT_ENDPOINT_CANDIDATES.length, timestamp: new Date().toISOString() }));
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
