#!/usr/bin/env node
// stdio -> HTTP bridge for K-ALEF's kalef-mcp (/mcp) and mqsga-mcp (/mqsga/mcp).
//
// K-ALEF requires a bearer credential AND a fresh per-agent LICK HMAC-SHA256
// signature on every call (services/kalef/app.py `_mcp_lick_verified`). MCP
// clients only send static headers, so this bridge signs each JSON-RPC message
// it forwards:
//   message   = `${ts}.${nonce}.POST.${urlPath}.${sha256hex(body)}`
//   signature = hex(HMAC-SHA256(KALEF_MCP_LICK_KEY, message))
//
// Env (all required, from Key Vault — never commit values):
//   KALEF_MCP_URL          e.g. https://mcp-kalef.korenet.cloud/mcp
//   KALEF_MCP_TOKEN        shared KALEF_MCP_TOKEN or a fleet RS256 JWT
//   KALEF_MCP_LICK_KEY_ID  key id in kalef-secrets/mcp-lick-keys
//                          (with a fleet JWT it must equal the JWT `sub`)
//   KALEF_MCP_LICK_KEY     the LICK key for that key id

'use strict';

const crypto = require('crypto');
const readline = require('readline');

const REQUIRED = ['KALEF_MCP_URL', 'KALEF_MCP_TOKEN', 'KALEF_MCP_LICK_KEY_ID', 'KALEF_MCP_LICK_KEY'];
const missing = REQUIRED.filter((name) => !process.env[name]);
if (missing.length) {
  process.stderr.write(`kalef-mcp-lick-bridge: missing env ${missing.join(', ')}\n`);
  process.exit(1);
}

const url = new URL(process.env.KALEF_MCP_URL);
if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash || url.hostname !== 'mcp-kalef.korenet.cloud' || !['/mcp', '/mqsga/mcp'].includes(url.pathname)) {
  process.stderr.write('kalef-mcp-lick-bridge: invalid approved HTTPS endpoint\n');
  process.exit(1);
}
const token = process.env.KALEF_MCP_TOKEN;
const keyId = process.env.KALEF_MCP_LICK_KEY_ID;
const key = process.env.KALEF_MCP_LICK_KEY;

function lickHeaders(body) {
  const ts = String(Math.floor(Date.now() / 1000));
  const nonce = crypto.randomBytes(16).toString('hex');
  const digest = crypto.createHash('sha256').update(body).digest('hex');
  const message = `${ts}.${nonce}.POST.${url.pathname}.${digest}`;
  return {
    'X-Kore-LICK-KeyId': keyId,
    'X-Kore-LICK-Timestamp': ts,
    'X-Kore-LICK-Nonce': nonce,
    'X-Kore-LICK-Signature': crypto.createHmac('sha256', key).update(message).digest('hex'),
  };
}

function emit(message) {
  process.stdout.write(`${JSON.stringify(message)}\n`);
}

function rpcError(id, code, message) {
  return { jsonrpc: '2.0', id, error: { code, message } };
}

async function forward(line) {
  let parsed;
  try {
    parsed = JSON.parse(line);
  } catch {
    emit(rpcError(null, -32700, 'parse error'));
    return;
  }
  const id = parsed && Object.prototype.hasOwnProperty.call(parsed, 'id') ? parsed.id : undefined;
  const body = Buffer.from(line, 'utf8');
  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        Authorization: `Bearer ${token}`,
        ...lickHeaders(body),
      },
      body,
      redirect: 'error',
      signal: AbortSignal.timeout(30000),
    });
    const text = await res.text();
    if (id === undefined) return; // notification: nothing to return
    let reply;
    try {
      reply = text ? JSON.parse(text) : null;
    } catch {
      reply = null;
    }
    if (reply && reply.jsonrpc === '2.0') {
      if (reply.id === null || reply.id === undefined) reply.id = id;
      emit(reply);
    } else {
      emit(rpcError(id, -32603, `K-ALEF returned HTTP ${res.status}`));
    }
  } catch (err) {
    if (id !== undefined) emit(rpcError(id, -32603, `K-ALEF unreachable: ${err.message}`));
  }
}

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on('line', (line) => {
  if (line.trim()) forward(line);
});
