#!/usr/bin/env node
/**
 * KoreNet Microsoft Graph MCP Server — port 9093
 * Posts operational alerts to a Teams channel via Microsoft Graph (app token)
 * or an incoming Teams webhook. Fails closed: the tool only reports posted:true
 * after the transport confirms a 2xx; missing config or a non-2xx surfaces as a
 * real error instead of an unconditional success.
 * Tools: msgraph.postTeamsMessage
 */
'use strict';
const http = require('http');
const https = require('https');
const { randomUUID } = require('crypto');

const PORT = 9093;
const SERVER_NAME = 'graph-mcp';
const SERVER_VERSION = '1.1.0';
const GRAPH_BASE = (process.env.GRAPH_API_BASE || 'https://graph.microsoft.com/v1.0').replace(/\/+$/, '');
// Static bearer still wins; otherwise mint one via client credentials
// (MicrosoftGraph-TenantId/ClientId/ClientSecret from Key Vault, surfaced as
// GRAPH_TENANT_ID/GRAPH_CLIENT_ID/GRAPH_CLIENT_SECRET).
const GRAPH_ACCESS_TOKEN = process.env.GRAPH_ACCESS_TOKEN || '';
const GRAPH_TENANT_ID = process.env.GRAPH_TENANT_ID || process.env.TEAMS_TENANT_ID || '';
const GRAPH_CLIENT_ID = process.env.GRAPH_CLIENT_ID || process.env.TEAMS_CLIENT_ID || '';
const GRAPH_CLIENT_SECRET = process.env.GRAPH_CLIENT_SECRET || process.env.TEAMS_CLIENT_SECRET || '';
const TEAMS_TEAM_ID = process.env.TEAMS_TEAM_ID || '';
const TEAMS_CHANNEL_ID = process.env.TEAMS_CHANNEL_ID || '';
const TEAMS_WEBHOOK_URL = process.env.TEAMS_WEBHOOK_URL || '';
const GRAPH_TIMEOUT_MS = Number(process.env.GRAPH_TIMEOUT_MS || 8000);

const TOOLS = [
  {
    name: 'msgraph.postTeamsMessage',
    description: 'Post a structured operational alert to a KoreNet Teams channel via Microsoft Graph',
    inputSchema: {
      type: 'object',
      required: ['channel', 'title', 'body'],
      properties: {
        channel: { type: 'string', description: 'Teams channel ID (19:...@thread...) or configured channel; falls back to TEAMS_CHANNEL_ID' },
        title: { type: 'string', description: 'Alert title / subject line' },
        body: { type: 'string', description: 'Alert body text or HTML' },
        severity: { type: 'string', enum: ['CRITICAL','HIGH','MEDIUM','LOW','INFO'], default: 'INFO' },
        correlationId: { type: 'string', description: 'Correlation ID for traceability' },
        facts: { type: 'array', description: 'Key-value facts for Adaptive Card table', items: { type: 'object', properties: { title:{type:'string'}, value:{type:'string'} } } }
      }
    }
  }
];

function buildAdaptiveCard(args, correlationId) {
  const severityColor = { CRITICAL:'attention', HIGH:'warning', MEDIUM:'accent', LOW:'default', INFO:'good' }[args.severity||'INFO'] || 'default';
  return {
    type: 'AdaptiveCard',
    $schema: 'http://adaptivecards.io/schemas/adaptive-card.json',
    version: '1.5',
    body: [
      { type:'TextBlock', text: `${args.severity||'INFO'} — ${args.title}`, weight:'Bolder', size:'Medium', color: severityColor },
      { type:'TextBlock', text: args.body, wrap: true },
      ...(args.facts && args.facts.length ? [{ type:'FactSet', facts: args.facts.map(f => ({ title:f.title, value:f.value })) }] : []),
      { type:'TextBlock', text: `correlationId: ${correlationId}`, isSubtle: true, size:'Small', spacing:'Medium' }
    ]
  };
}

function httpSend(method, fullUrl, headers, body) {
  return new Promise((resolve, reject) => {
    const urlObj = new URL(fullUrl);
    const mod = urlObj.protocol === 'https:' ? https : http;
    const payload = typeof body === 'string' ? body : JSON.stringify(body);
    const h = { 'Content-Type': 'application/json', Accept: 'application/json', 'Content-Length': Buffer.byteLength(payload), ...headers };
    const req = mod.request({
      hostname: urlObj.hostname, port: urlObj.port || (urlObj.protocol === 'https:' ? 443 : 80),
      path: urlObj.pathname + urlObj.search, method, headers: h, timeout: GRAPH_TIMEOUT_MS
    }, (res) => {
      let data = '';
      res.on('data', (c) => { data += c; });
      res.on('end', () => {
        if (res.statusCode < 200 || res.statusCode >= 300) { reject(new Error(`Teams transport error ${res.statusCode}: ${data.slice(0, 300)}`)); return; }
        let parsed = null;
        try { parsed = data ? JSON.parse(data) : {}; } catch (_) { parsed = { raw: data }; }
        resolve({ status: res.statusCode, body: parsed });
      });
    });
    req.on('error', reject);
    req.on('timeout', () => { req.destroy(); reject(new Error('Teams transport timeout')); });
    req.write(payload); req.end();
  });
}

let _cachedToken = null;   // { token, expiresAt }
async function graphToken() {
  if (GRAPH_ACCESS_TOKEN) return GRAPH_ACCESS_TOKEN;
  if (_cachedToken && Date.now() < _cachedToken.expiresAt - 60000) return _cachedToken.token;
  if (!GRAPH_TENANT_ID || !GRAPH_CLIENT_ID || !GRAPH_CLIENT_SECRET) return '';
  const form = new URLSearchParams({
    client_id: GRAPH_CLIENT_ID, client_secret: GRAPH_CLIENT_SECRET,
    grant_type: 'client_credentials', scope: 'https://graph.microsoft.com/.default'
  }).toString();
  const res = await httpSend('POST', `https://login.microsoftonline.com/${GRAPH_TENANT_ID}/oauth2/v2.0/token`, { 'Content-Type': 'application/x-www-form-urlencoded' }, form);
  if (!res.body || !res.body.access_token) throw new Error('Graph token request returned no access_token');
  _cachedToken = { token: res.body.access_token, expiresAt: Date.now() + (res.body.expires_in || 3600) * 1000 };
  return _cachedToken.token;
}

async function postTeamsMessage(args) {
  if (!args.channel) throw new Error('channel is required');
  if (!args.title) throw new Error('title is required');
  if (!args.body) throw new Error('body is required');

  const correlationId = args.correlationId || randomUUID().replace(/-/g,'').substring(0,12).toUpperCase();
  const ts = new Date().toISOString();
  const card = buildAdaptiveCard(args, correlationId);

  console.log(JSON.stringify({ level: args.severity||'INFO', server: SERVER_NAME, channel: args.channel, title: args.title, correlationId, timestamp: ts }));

  // Preferred: Microsoft Graph channel message (app token, minted on demand).
  // Graph rejects app-only channel posts outside import scenarios — on any
  // transport failure we fall through to the incoming webhook so a broken
  // Graph path can never silently swallow an alert.
  const token = await graphToken().catch(() => '');
  if (token && TEAMS_TEAM_ID) {
    const channelId = (args.channel && args.channel.includes('@thread')) ? args.channel : (TEAMS_CHANNEL_ID || args.channel);
    if (channelId) {
      try {
        const attachmentId = randomUUID();
        const message = {
          body: { contentType: 'html', content: `<attachment id="${attachmentId}"></attachment>` },
          attachments: [{ id: attachmentId, contentType: 'application/vnd.microsoft.card.adaptive', contentUrl: null, content: JSON.stringify(card), name: null, thumbnailUrl: null }]
        };
        const url = `${GRAPH_BASE}/teams/${encodeURIComponent(TEAMS_TEAM_ID)}/channels/${encodeURIComponent(channelId)}/messages`;
        const res = await httpSend('POST', url, { Authorization: `Bearer ${token}` }, message);
        return { correlationId, channel: channelId, title: args.title, severity: args.severity||'INFO', posted: true, transport: 'graph', messageId: res.body && res.body.id, timestamp: ts };
      } catch (graphErr) {
        console.log(JSON.stringify({ level:'WARN', server: SERVER_NAME, message: `Graph post failed (${graphErr.message.slice(0,120)}); falling back to webhook`, correlationId, timestamp: new Date().toISOString() }));
        if (!TEAMS_WEBHOOK_URL) throw graphErr;
      }
    }
  }

  if (TEAMS_WEBHOOK_URL) {
    // Power Automate webhook schema requires a top-level 'text' string even
    // when an Adaptive Card attachment is present.
    const payload = { type:'message', text: `${args.severity||'INFO'} — ${args.title}: ${args.body}`, attachments:[{ contentType:'application/vnd.microsoft.card.adaptive', contentUrl:'', content: card }] };
    await httpSend('POST', TEAMS_WEBHOOK_URL, {}, payload);
    return { correlationId, channel: args.channel, title: args.title, severity: args.severity||'INFO', posted: true, transport: 'webhook', timestamp: ts };
  }

  throw new Error('No Teams delivery configured: set TEAMS_TEAM_ID + (GRAPH_ACCESS_TOKEN or GRAPH_TENANT_ID/GRAPH_CLIENT_ID/GRAPH_CLIENT_SECRET) for Graph, or TEAMS_WEBHOOK_URL for the incoming webhook');
}

function mcpDispatch(req) {
  const { method, params, id } = req;
  try {
    if (method === 'initialize') {
      return { jsonrpc:'2.0', id, result: { protocolVersion:'2024-11-05', capabilities:{ tools:{} }, serverInfo:{ name:SERVER_NAME, version:SERVER_VERSION } } };
    }
    if (method === 'notifications/initialized') return null;
    if (method === 'tools/list') return { jsonrpc:'2.0', id, result: { tools: TOOLS } };
    if (method === 'tools/call') {
      if (params.name !== 'msgraph.postTeamsMessage') {
        return { jsonrpc:'2.0', id, error:{ code:-32601, message:`Unknown tool: ${params.name}` } };
      }
      return postTeamsMessage(params.arguments || {})
        .then((result) => ({ jsonrpc:'2.0', id, result: { content:[{ type:'text', text: JSON.stringify(result, null, 2) }] } }))
        .catch((e) => ({ jsonrpc:'2.0', id, error: { code:-32603, message: e.message } }));
    }
    if (method === 'ping') return { jsonrpc:'2.0', id, result:{} };
    return { jsonrpc:'2.0', id, error:{ code:-32601, message:`Method not found: ${method}` } };
  } catch(e) {
    return { jsonrpc:'2.0', id, error:{ code:-32603, message: e.message } };
  }
}

const server = http.createServer((req, res) => {
  const cors = { 'Access-Control-Allow-Origin':'*','Access-Control-Allow-Methods':'GET,POST,OPTIONS','Access-Control-Allow-Headers':'Content-Type,Accept,Mcp-Session-Id' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); res.end(); return; }
  if (req.url === '/health' || req.url === '/') {
    res.writeHead(200, { ...cors, 'Content-Type':'application/json' });
    res.end(JSON.stringify({ status:'healthy', server: SERVER_NAME, port: PORT, transport: ((GRAPH_ACCESS_TOKEN || (GRAPH_TENANT_ID && GRAPH_CLIENT_ID && GRAPH_CLIENT_SECRET)) && TEAMS_TEAM_ID) ? 'graph' : (TEAMS_WEBHOOK_URL ? 'webhook' : 'unconfigured'), timestamp: new Date().toISOString() }));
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
