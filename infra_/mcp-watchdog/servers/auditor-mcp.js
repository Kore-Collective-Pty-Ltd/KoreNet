#!/usr/bin/env node
/**
 * KoreNet Auditor MCP Server — port 9114 (READ-ONLY)
 *
 * Strictly read-only audit observability. This server exposes ONLY non-mutating
 * tools for inspecting audit trails, settlement evidence, reconciliation state,
 * and exception queues. It has NO access to:
 *   - Key Vault secrets (no signing keys, no JWT generation)
 *   - Service Bus publish/send (no event emission)
 *   - Runbook execution (no state changes)
 *   - Payment/settlement mutation
 *
 * Authentication: Workload Identity (Azure AD managed identity) via
 * `uami-mcp-auditor`. The runtime token is issued by Azure AD — no static
 * JWT or secret is stored.
 *
 * RBAC: Service Bus Data Receiver ONLY (peek audit events, no publish).
 */
'use strict';
const http = require('http');
const https = require('https');
const { randomUUID } = require('crypto');

const PORT = 9116;
const SERVER_NAME = 'auditor-mcp';
const SERVER_VERSION = '1.0.0';

// API base for read-only queries — no fallback to canned data.
const KORENET_API_BASE_URL =
  (process.env.KORENET_API_BASE_URL || process.env.KORENET_API_URL || '').replace(/\/+$/, '');

// Workload Identity: token acquired at runtime from Azure AD IMDS.
// No static bearer token — the managed identity issues short-lived tokens.
const AZURE_IMDS_ENDPOINT = 'http://169.254.169.254/metadata/identity/oauth2/token';
const AZURE_IMDS_API_VERSION = '2019-08-01';
const AZURE_CLIENT_ID = process.env.AZURE_CLIENT_ID || '';
const KORENET_API_SCOPE = process.env.KORENET_API_SCOPE || 'api://korenet-api/.default';

let _cachedToken = null;
let _tokenExpiresAt = 0;

async function getWorkloadIdentityToken() {
  const now = Date.now();
  if (_cachedToken && now < _tokenExpiresAt - 60000) {
    return _cachedToken;
  }

  // Try Workload Identity (projected token) first, then IMDS fallback.
  const tokenFile = process.env.AZURE_FEDERATED_TOKEN_FILE;
  if (tokenFile) {
    const fs = require('fs');
    const federatedToken = fs.readFileSync(tokenFile, 'utf8').trim();
    const tenantId = process.env.AZURE_TENANT_ID;
    const clientId = AZURE_CLIENT_ID;

    const body = new URLSearchParams({
      grant_type: 'urn:ietf:params:oauth:grant-type:jwt-bearer',
      client_id: clientId,
      client_assertion_type: 'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',
      client_assertion: federatedToken,
      scope: KORENET_API_SCOPE,
      requested_token_use: 'on_behalf_of',
    });

    const tokenUrl = `https://login.microsoftonline.com/${tenantId}/oauth2/v2.0/token`;
    const resp = await httpPost(tokenUrl, body.toString(), {
      'Content-Type': 'application/x-www-form-urlencoded',
    });
    const parsed = JSON.parse(resp);
    _cachedToken = parsed.access_token;
    _tokenExpiresAt = now + (parsed.expires_in * 1000);
    return _cachedToken;
  }

  // IMDS fallback (VM-level managed identity).
  const params = new URLSearchParams({
    'api-version': AZURE_IMDS_API_VERSION,
    resource: KORENET_API_SCOPE,
  });
  if (AZURE_CLIENT_ID) params.set('client_id', AZURE_CLIENT_ID);

  const url = `${AZURE_IMDS_ENDPOINT}?${params}`;
  const resp = await httpGet(url, { Metadata: 'true' });
  const parsed = JSON.parse(resp);
  _cachedToken = parsed.access_token;
  _tokenExpiresAt = now + (Number(parsed.expires_in || 3600) * 1000);
  return _cachedToken;
}

// --- Read-only tools ---
const TOOLS = [
  {
    name: 'auditor.getAuditTrail',
    description: 'Read audit trail entries for a given correlationId or time range. Read-only.',
    inputSchema: {
      type: 'object',
      properties: {
        correlationId: { type: 'string', description: 'Filter by correlationId' },
        from: { type: 'string', description: 'Start datetime (ISO 8601)' },
        to: { type: 'string', description: 'End datetime (ISO 8601)' },
        limit: { type: 'integer', description: 'Max records', default: 100 },
      },
    },
  },
  {
    name: 'auditor.getSettlementEvidence',
    description: 'Read settlement evidence records (sealed attestations). Read-only.',
    inputSchema: {
      type: 'object',
      properties: {
        settlementId: { type: 'string', description: 'Specific settlement ID' },
        corridor: { type: 'string', description: 'Filter by corridor (e.g. ZA-NG)' },
        date: { type: 'string', description: 'Date in YYYY-MM-DD format' },
        limit: { type: 'integer', description: 'Max records', default: 50 },
      },
    },
  },
  {
    name: 'auditor.getReconciliationState',
    description: 'Read reconciliation state — matched, unmatched, exception counts. Read-only.',
    inputSchema: {
      type: 'object',
      properties: {
        date: { type: 'string', description: 'Date in YYYY-MM-DD format, defaults to today' },
      },
    },
  },
  {
    name: 'auditor.getExceptionQueue',
    description: 'Read exception queue — type, count, oldest per category. Read-only.',
    inputSchema: {
      type: 'object',
      properties: {
        severity: { type: 'string', enum: ['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'], default: 'ALL' },
        limit: { type: 'integer', default: 100 },
      },
    },
  },
  {
    name: 'auditor.getSlaCompliance',
    description: 'Read SLA compliance metrics — target vs actual settlement times. Read-only.',
    inputSchema: {
      type: 'object',
      properties: {
        window: { type: 'string', description: 'Time window: TODAY, LAST_7D, LAST_30D', default: 'TODAY' },
      },
    },
  },
  {
    name: 'auditor.getRunbookHistory',
    description: 'Read runbook execution history (audit log). Read-only — cannot trigger execution.',
    inputSchema: {
      type: 'object',
      properties: {
        runbookId: { type: 'string', description: 'Filter by runbook ID' },
        outcome: { type: 'string', enum: ['ALL', 'EXECUTED', 'REJECTED', 'DRY_RUN'], default: 'ALL' },
        limit: { type: 'integer', default: 50 },
      },
    },
  },
  {
    name: 'auditor.getPnrStatus',
    description: 'Read current PNR preflight status (armed/disarmed, kill-switch state). Read-only.',
    inputSchema: {
      type: 'object',
      properties: {},
    },
  },
];

// --- HTTP helpers (Node.js built-ins) ---
function httpGet(url, headers = {}) {
  return new Promise((resolve, reject) => {
    const mod = url.startsWith('https') ? https : http;
    const req = mod.get(url, { headers, timeout: 15000 }, (res) => {
      let data = '';
      res.on('data', (chunk) => (data += chunk));
      res.on('end', () => {
        if (res.statusCode >= 200 && res.statusCode < 300) resolve(data);
        else reject(new Error(`HTTP ${res.statusCode}: ${data.slice(0, 500)}`));
      });
    });
    req.on('error', reject);
    req.on('timeout', () => { req.destroy(); reject(new Error('Request timeout')); });
  });
}

function httpPost(url, body, headers = {}) {
  return new Promise((resolve, reject) => {
    const mod = url.startsWith('https') ? https : http;
    const parsed = new URL(url);
    const opts = {
      hostname: parsed.hostname,
      port: parsed.port || (parsed.protocol === 'https:' ? 443 : 80),
      path: parsed.pathname + parsed.search,
      method: 'POST',
      headers: { ...headers, 'Content-Length': Buffer.byteLength(body) },
      timeout: 15000,
    };
    const req = mod.request(opts, (res) => {
      let data = '';
      res.on('data', (chunk) => (data += chunk));
      res.on('end', () => {
        if (res.statusCode >= 200 && res.statusCode < 300) resolve(data);
        else reject(new Error(`HTTP ${res.statusCode}: ${data.slice(0, 500)}`));
      });
    });
    req.on('error', reject);
    req.on('timeout', () => { req.destroy(); reject(new Error('Request timeout')); });
    req.write(body);
    req.end();
  });
}

async function apiGet(path) {
  if (!KORENET_API_BASE_URL) {
    throw new Error('KORENET_API_BASE_URL not configured — auditor-mcp cannot reach the API.');
  }
  const token = await getWorkloadIdentityToken();
  const url = `${KORENET_API_BASE_URL}${path}`;
  return httpGet(url, {
    Authorization: `Bearer ${token}`,
    'X-Correlation-Id': randomUUID(),
    'X-MCP-Server': SERVER_NAME,
    'X-Access-Level': 'read-only',
  });
}

// --- Tool dispatch ---
async function handleToolCall(toolName, args) {
  switch (toolName) {
    case 'auditor.getAuditTrail': {
      const params = new URLSearchParams();
      if (args.correlationId) params.set('correlationId', args.correlationId);
      if (args.from) params.set('from', args.from);
      if (args.to) params.set('to', args.to);
      params.set('limit', String(args.limit || 100));
      return JSON.parse(await apiGet(`/api/v1/audit/trail?${params}`));
    }
    case 'auditor.getSettlementEvidence': {
      const params = new URLSearchParams();
      if (args.settlementId) params.set('settlementId', args.settlementId);
      if (args.corridor) params.set('corridor', args.corridor);
      if (args.date) params.set('date', args.date);
      params.set('limit', String(args.limit || 50));
      return JSON.parse(await apiGet(`/api/v1/audit/settlement-evidence?${params}`));
    }
    case 'auditor.getReconciliationState': {
      const params = new URLSearchParams();
      if (args.date) params.set('date', args.date);
      return JSON.parse(await apiGet(`/api/v1/reconciliation/summary?${params}`));
    }
    case 'auditor.getExceptionQueue': {
      const params = new URLSearchParams();
      if (args.severity && args.severity !== 'ALL') params.set('severity', args.severity);
      params.set('limit', String(args.limit || 100));
      return JSON.parse(await apiGet(`/api/v1/exceptions/summary?${params}`));
    }
    case 'auditor.getSlaCompliance': {
      const params = new URLSearchParams();
      params.set('window', args.window || 'TODAY');
      return JSON.parse(await apiGet(`/api/v1/sla/status?${params}`));
    }
    case 'auditor.getRunbookHistory': {
      const params = new URLSearchParams();
      if (args.runbookId) params.set('runbookId', args.runbookId);
      if (args.outcome && args.outcome !== 'ALL') params.set('outcome', args.outcome);
      params.set('limit', String(args.limit || 50));
      return JSON.parse(await apiGet(`/api/v1/audit/runbook-history?${params}`));
    }
    case 'auditor.getPnrStatus': {
      return JSON.parse(await apiGet('/api/v1/pnr/go-live/status'));
    }
    default:
      throw new Error(`Unknown tool: ${toolName}`);
  }
}

// --- MCP HTTP transport ---
function jsonRpcResponse(id, result) {
  return JSON.stringify({ jsonrpc: '2.0', id, result });
}

function jsonRpcError(id, code, message) {
  return JSON.stringify({ jsonrpc: '2.0', id, error: { code, message } });
}

const server = http.createServer(async (req, res) => {
  // Health check
  if (req.url === '/health' && req.method === 'GET') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({
      status: 'healthy',
      server: SERVER_NAME,
      version: SERVER_VERSION,
      accessLevel: 'READ_ONLY',
      capabilities: TOOLS.map((t) => t.name),
      timestamp: new Date().toISOString(),
    }));
    return;
  }

  // MCP endpoint
  if (req.url === '/mcp' && req.method === 'POST') {
    let body = '';
    for await (const chunk of req) body += chunk;

    let parsed;
    try {
      parsed = JSON.parse(body);
    } catch {
      res.writeHead(400, { 'Content-Type': 'application/json' });
      res.end(jsonRpcError(null, -32700, 'Parse error'));
      return;
    }

    const { id, method, params } = parsed;
    res.setHeader('Content-Type', 'application/json');

    try {
      switch (method) {
        case 'initialize':
          res.writeHead(200);
          res.end(jsonRpcResponse(id, {
            protocolVersion: '2024-11-05',
            capabilities: { tools: { listChanged: false } },
            serverInfo: { name: SERVER_NAME, version: SERVER_VERSION },
          }));
          break;

        case 'tools/list':
          res.writeHead(200);
          res.end(jsonRpcResponse(id, { tools: TOOLS }));
          break;

        case 'tools/call': {
          const { name, arguments: args } = params || {};
          const toolExists = TOOLS.find((t) => t.name === name);
          if (!toolExists) {
            res.writeHead(200);
            res.end(jsonRpcResponse(id, {
              content: [{ type: 'text', text: `Error: unknown tool "${name}"` }],
              isError: true,
            }));
            break;
          }
          const result = await handleToolCall(name, args || {});
          res.writeHead(200);
          res.end(jsonRpcResponse(id, {
            content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
          }));
          break;
        }

        default:
          res.writeHead(200);
          res.end(jsonRpcError(id, -32601, `Method not found: ${method}`));
      }
    } catch (err) {
      console.error(JSON.stringify({
        level: 'ERROR', server: SERVER_NAME,
        error: err.message, method, timestamp: new Date().toISOString(),
      }));
      res.writeHead(200);
      res.end(jsonRpcResponse(id, {
        content: [{ type: 'text', text: `Error: ${err.message}` }],
        isError: true,
      }));
    }
    return;
  }

  res.writeHead(404);
  res.end('Not found');
});

server.listen(PORT, () => {
  console.log(JSON.stringify({
    level: 'INFO',
    server: SERVER_NAME,
    version: SERVER_VERSION,
    port: PORT,
    accessLevel: 'READ_ONLY',
    tools: TOOLS.map((t) => t.name),
    auth: 'WorkloadIdentity (Azure AD managed identity — no static JWT)',
    timestamp: new Date().toISOString(),
  }));
});
