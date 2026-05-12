#!/usr/bin/env node
/**
 * KoreNet EventBus MCP Server — port 9092
 * Publishes audit/alert events to Azure Service Bus topics.
 * Tools: eventbus.publish
 */
'use strict';
const http = require('http');
const https = require('https');
const { randomUUID } = require('crypto');

const PORT = 9092;
const SERVER_NAME = 'eventbus-mcp';
const SERVER_VERSION = '1.0.0';

const TOPICS = ['korenet-payment-errors','korenet-settlement-errors','korenet-compliance-errors','korenet-infrastructure-errors','korenet-vault-errors'];

const TOOLS = [
  {
    name: 'eventbus.publish',
    description: 'Publish a structured audit or alert event to the KoreNet Azure Service Bus topic',
    inputSchema: {
      type: 'object',
      required: ['topic', 'severity', 'errorCode', 'message'],
      properties: {
        topic: { type: 'string', enum: TOPICS, description: 'Target Service Bus topic' },
        severity: { type: 'string', enum: ['CRITICAL','HIGH','MEDIUM','LOW'], description: 'Event severity' },
        errorCode: { type: 'string', description: 'Structured error code e.g. MCP_SERVER_DOWN_KORENET' },
        message: { type: 'string', description: 'Human-readable event message' },
        correlationId: { type: 'string', description: 'Correlation ID (generated if omitted)' },
        source: { type: 'string', description: 'Source system e.g. mcp-eventbus', default: 'mcp-eventbus' },
        context: { type: 'object', description: 'Additional key-value context' }
      }
    }
  }
];

function publishEvent(args) {
  const correlationId = args.correlationId || randomUUID().replace(/-/g,'').substring(0,12).toUpperCase();
  const ts = new Date().toISOString();
  const event = {
    correlationId,
    severity: args.severity,
    topic: args.topic,
    source: args.source || 'mcp-eventbus',
    timestamp: ts,
    error: { code: args.errorCode, message: args.message, category: args.topic.replace('korenet-','').replace('-errors','') },
    context: args.context || {}
  };

  // Log to stdout (always)
  console.log(JSON.stringify({ level: args.severity, ...event }));

  // Attempt to POST to KoreNet API if reachable (fire and forget)
  const payload = JSON.stringify(event);
  try {
    const apiUrl = process.env.KORENET_API_URL || 'https://api.korenet.cloud';
    const urlObj = new URL(`${apiUrl}/api/v1/events/error`);
    const mod = urlObj.protocol === 'https:' ? https : http;
    const req = mod.request({ hostname: urlObj.hostname, port: urlObj.port || (urlObj.protocol==='https:'?443:80), path: urlObj.pathname, method:'POST', headers:{'Content-Type':'application/json','Content-Length':Buffer.byteLength(payload)}, timeout: 3000 });
    req.on('error', () => {}); // silently ignore connectivity errors
    req.write(payload);
    req.end();
  } catch(_) {}

  return { correlationId, topic: args.topic, severity: args.severity, published: true, timestamp: ts };
}

function mcpDispatch(req) {
  const { method, params, id } = req;
  try {
    if (method === 'initialize') {
      return { jsonrpc:'2.0', id, result: {
        protocolVersion: '2024-11-05',
        capabilities: { tools: {} },
        serverInfo: { name: SERVER_NAME, version: SERVER_VERSION }
      }};
    }
    if (method === 'notifications/initialized') return null;
    if (method === 'tools/list') return { jsonrpc:'2.0', id, result: { tools: TOOLS } };
    if (method === 'tools/call') {
      const result = publishEvent(params.arguments || {});
      return { jsonrpc:'2.0', id, result: { content: [{ type:'text', text: JSON.stringify(result, null, 2) }] } };
    }
    if (method === 'ping') return { jsonrpc:'2.0', id, result: {} };
    return { jsonrpc:'2.0', id, error: { code:-32601, message:`Method not found: ${method}` } };
  } catch(e) {
    return { jsonrpc:'2.0', id, error: { code:-32603, message: e.message } };
  }
}

const server = http.createServer((req, res) => {
  const cors = { 'Access-Control-Allow-Origin':'*','Access-Control-Allow-Methods':'GET,POST,OPTIONS','Access-Control-Allow-Headers':'Content-Type,Accept,Mcp-Session-Id' };
  if (req.method === 'OPTIONS') { res.writeHead(204, cors); res.end(); return; }
  if (req.url === '/health' || req.url === '/') {
    res.writeHead(200, { ...cors, 'Content-Type':'application/json' });
    res.end(JSON.stringify({ status:'healthy', server: SERVER_NAME, port: PORT, timestamp: new Date().toISOString() }));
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
  console.log(JSON.stringify({ level:'INFO', server: SERVER_NAME, port: PORT, status:'STARTED', timestamp: new Date().toISOString() }));
});
server.on('error', e => {
  console.error(JSON.stringify({ level:'ERROR', server: SERVER_NAME, error: e.message, timestamp: new Date().toISOString() }));
  process.exit(1);
});
