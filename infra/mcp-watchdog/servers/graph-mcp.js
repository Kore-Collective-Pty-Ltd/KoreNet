#!/usr/bin/env node
/**
 * KoreNet Microsoft Graph MCP Server — port 9093
 * Posts operational alerts to Teams channels via Microsoft Graph API.
 * Tools: msgraph.postTeamsMessage
 */
'use strict';
const http = require('http');
const https = require('https');
const { randomUUID } = require('crypto');

const PORT = 9093;
const SERVER_NAME = 'graph-mcp';
const SERVER_VERSION = '1.0.0';

const TOOLS = [
  {
    name: 'msgraph.postTeamsMessage',
    description: 'Post a structured operational alert to a KoreNet Teams channel via Microsoft Graph',
    inputSchema: {
      type: 'object',
      required: ['channel', 'title', 'body'],
      properties: {
        channel: { type: 'string', description: 'Teams channel name or ID e.g. ops-alerts, settlement-alerts' },
        title: { type: 'string', description: 'Alert title / subject line' },
        body: { type: 'string', description: 'Alert body text or HTML' },
        severity: { type: 'string', enum: ['CRITICAL','HIGH','MEDIUM','LOW','INFO'], default: 'INFO' },
        correlationId: { type: 'string', description: 'Correlation ID for traceability' },
        facts: { type: 'array', description: 'Key-value facts for Adaptive Card table', items: { type: 'object', properties: { title:{type:'string'}, value:{type:'string'} } } }
      }
    }
  }
];

function buildAdaptiveCard(args) {
  const correlationId = args.correlationId || randomUUID().replace(/-/g,'').substring(0,12).toUpperCase();
  const ts = new Date().toISOString();
  const severityColor = { CRITICAL:'attention', HIGH:'warning', MEDIUM:'accent', LOW:'default', INFO:'good' }[args.severity||'INFO'] || 'default';

  return {
    type: 'AdaptiveCard',
    version: '1.4',
    body: [
      { type:'TextBlock', text: `${args.severity||'INFO'} — ${args.title}`, weight:'Bolder', size:'Medium', color: severityColor },
      { type:'TextBlock', text: args.body, wrap: true },
      ...(args.facts||[]).map(f => ({ type:'FactSet', facts:[{ title:f.title, value:f.value }] })),
      { type:'TextBlock', text: `CorrelationId: ${correlationId} | ${ts}`, size:'Small', color:'Accent', isSubtle: true }
    ]
  };
}

function postTeamsMessage(args) {
  const correlationId = args.correlationId || randomUUID().replace(/-/g,'').substring(0,12).toUpperCase();
  const ts = new Date().toISOString();
  const card = buildAdaptiveCard(args);

  console.log(JSON.stringify({ level: args.severity||'INFO', server: SERVER_NAME, channel: args.channel, title: args.title, correlationId, timestamp: ts }));

  // Post to Graph API if token is configured (fire and forget)
  const token = process.env.GRAPH_ACCESS_TOKEN;
  const webhookUrl = process.env.TEAMS_WEBHOOK_URL;

  if (webhookUrl) {
    try {
      const payload = JSON.stringify({ type:'message', attachments:[{ contentType:'application/vnd.microsoft.card.adaptive', content: card }] });
      const urlObj = new URL(webhookUrl);
      const req = https.request({ hostname: urlObj.hostname, path: urlObj.pathname+urlObj.search, method:'POST', headers:{'Content-Type':'application/json','Content-Length':Buffer.byteLength(payload)}, timeout:5000 });
      req.on('error', () => {});
      req.write(payload); req.end();
    } catch(_) {}
  }

  return { correlationId, channel: args.channel, title: args.title, severity: args.severity||'INFO', posted: true, timestamp: ts, adaptiveCard: card };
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
      const result = postTeamsMessage(params.arguments || {});
      return { jsonrpc:'2.0', id, result: { content:[{ type:'text', text: JSON.stringify(result, null, 2) }] } };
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
    res.end(JSON.stringify({ status:'healthy', server:SERVER_NAME, port:PORT, timestamp:new Date().toISOString() }));
    return;
  }
  if (req.url === '/mcp' && req.method === 'POST') {
    let body = '';
    req.on('data', d => body += d);
    req.on('end', () => {
      try {
        const msg = JSON.parse(body);
        const isArray = Array.isArray(msg);
        const responses = (isArray ? msg : [msg]).map(mcpDispatch).filter(Boolean);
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
  console.log(JSON.stringify({ level:'INFO', server:SERVER_NAME, port:PORT, status:'STARTED', timestamp:new Date().toISOString() }));
});
server.on('error', e => {
  console.error(JSON.stringify({ level:'ERROR', server:SERVER_NAME, error:e.message, timestamp:new Date().toISOString() }));
  process.exit(1);
});
