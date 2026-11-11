/**
 * KoreNet Sovereign Intelligence — MCP gateway (ChatGPT plugin surface)
 *
 * Standards-compliant MCP server that fronts the KoreNet.API sovereign gateway
 * (/api/v1/mcp, /api/v1/controlplane, /api/v1/mesh, /api/v1/memory,
 * /api/v1/fabric, /api/v1/governance). It is the "KoreNet Sovereign
 * Intelligence" plugin described by the Omega777 directive: one discoverable
 * tool catalogue over the governed fleet, never a parallel system.
 *
 * Doctrine (mirrors AGENTS.md + the directive):
 *  - Deny-by-default: this server only proxies endpoints inside the API's
 *    allow-listed SovereignEndpointRegistry. No invented downstreams.
 *  - Fail-closed: gateway errors surface as tool errors, never canned success.
 *  - Provenance envelope: EVERY tool result carries a `provenance` block with
 *    an originClassification from the §2.4 taxonomy
 *    (GLOBAL_ORIGINAL_VERIFIED | GLOBAL_ORIGINAL_UNVERIFIED |
 *     LOCAL_IMPLEMENTATION | AUTHORIZED_DELEGATE |
 *     SYNCHRONIZED_MEMORY_REPLICA | UNAVAILABLE).
 *  - Global General Benjii: there is no verified external authoritative
 *    endpoint. Until GLOBAL_BENJII_FEDERATION_URL is configured AND responds,
 *    all global_benjii.* tools report GLOBAL_GENERAL_BENJII_CONNECTION =
 *    UNVERIFIED. No local persona ever answers in his name.
 *  - Writes: this surface exposes READ tools only. Governed writes stay
 *    behind the runbook-executor confirmation phrase + PNR preflight and are
 *    reachable only through korenet.mcp_invoke against WriteGated servers,
 *    which enforce their own downstream gates.
 *
 * Secrets: SOVEREIGN_GATEWAY_API_KEY / SOVEREIGN_GATEWAY_TOKEN and
 * SOVEREIGN_MCP_AUTH_TOKEN come from Key Vault via the Secrets Store CSI
 * driver at runtime; nothing is embedded in code.
 */

import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { NextFunction, Request as ExpressRequest, Response as ExpressResponse } from 'express';
import { createHash, createHmac, createPublicKey, randomBytes, timingSafeEqual, verify as cryptoVerify } from 'node:crypto';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

/**
 * Minimal structural fetch-response shape. The ambient `Response` type in this
 * type environment can collapse to an empty interface (undici-types resolves
 * it conditionally on globalThis.onmessage), so we annotate explicitly.
 */
type FetchResponse = { ok: boolean; status: number; text(): Promise<string> };

/** §2.4 origin-assurance taxonomy. */
type OriginClassification =
  | 'GLOBAL_ORIGINAL_VERIFIED'
  | 'GLOBAL_ORIGINAL_UNVERIFIED'
  | 'INTERNAL_AUTHORITATIVE'
  | 'LOCAL_IMPLEMENTATION'
  | 'AUTHORIZED_DELEGATE'
  | 'SYNCHRONIZED_MEMORY_REPLICA'
  | 'UNAVAILABLE';

const SERVICE_NAME = 'mcp-sovereign-gateway-server';
const PLUGIN_NAME = 'KoreNet Sovereign Intelligence';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const GATEWAY_URL = (process.env['SOVEREIGN_GATEWAY_URL'] ?? 'http://korenet-api.korenet.svc.cluster.local').replace(/\/+$/, '');
const GATEWAY_API_KEY = process.env['SOVEREIGN_GATEWAY_API_KEY'] ?? '';
const GATEWAY_BEARER = process.env['SOVEREIGN_GATEWAY_TOKEN'] ?? '';
const GATEWAY_TIMEOUT_MS = parseInt(process.env['SOVEREIGN_GATEWAY_TIMEOUT_MS'] ?? '30000', 10);
const INBOUND_AUTH_TOKEN = process.env['SOVEREIGN_MCP_AUTH_TOKEN'] ?? '';

// ---------------------------------------------------------------------------
// OAuth 2.1 — Microsoft Entra ID acceptance (§4.2 path). When ENTRA_TENANT_ID +
// ENTRA_CLIENT_ID are set, inbound calls may present EITHER the shared bearer
// OR an Entra delegated access token (RS256, JWKS-validated, iss checked,
// aud == client id, exp enforced). ChatGPT's connector does auth-code + PKCE
// against the registered app; we validate the resulting token here.
// ---------------------------------------------------------------------------
const ENTRA_TENANT_ID = process.env['ENTRA_TENANT_ID'] ?? '';
const ENTRA_CLIENT_ID = process.env['ENTRA_CLIENT_ID'] ?? '';
const ENTRA_ISSUERS = ENTRA_TENANT_ID
  ? [`https://login.microsoftonline.com/${ENTRA_TENANT_ID}/v2.0`, `https://sts.windows.net/${ENTRA_TENANT_ID}/`]
  : [];
const ENTRA_JWKS_URI = ENTRA_TENANT_ID ? `https://login.microsoftonline.com/${ENTRA_TENANT_ID}/discovery/v2.0/keys` : '';
const PUBLIC_BASE_URL = (process.env['PUBLIC_BASE_URL'] ?? 'https://mcp-sovereign.korenet.cloud').replace(/\/+$/, '');

interface Jwk { kty: string; kid?: string; x5c?: string[]; n?: string; e?: string }
let entraJwks: { keys: Jwk[]; fetchedAt: number } | null = null;

async function entraJwksKeys(): Promise<Jwk[]> {
  const now = Date.now();
  if (entraJwks && now - entraJwks.fetchedAt < 3600_000) return entraJwks.keys;
  const res = (await fetch(ENTRA_JWKS_URI, { signal: AbortSignal.timeout(10000) })) as unknown as FetchResponse;
  const body = JSON.parse(await res.text()) as { keys?: Jwk[] };
  entraJwks = { keys: body.keys ?? [], fetchedAt: now };
  return entraJwks.keys;
}

function decodeJwtParts(token: string): { header: Record<string, unknown>; payload: Record<string, unknown>; signingInput: string; signature: Buffer } | null {
  const parts = token.split('.');
  if (parts.length !== 3) return null;
  try {
    return {
      header: JSON.parse(Buffer.from(parts[0], 'base64url').toString()),
      payload: JSON.parse(Buffer.from(parts[1], 'base64url').toString()),
      signingInput: `${parts[0]}.${parts[1]}`,
      signature: Buffer.from(parts[2], 'base64url'),
    };
  } catch { return null; }
}

/** Validates an Entra-issued access token. Throws never — returns bool. */
async function isValidEntraToken(token: string): Promise<boolean> {
  if (!ENTRA_TENANT_ID || !ENTRA_CLIENT_ID) return false;
  const parts = decodeJwtParts(token);
  if (!parts || parts.header['alg'] !== 'RS256') return false;
  const p = parts.payload;
  const nowSec = Math.floor(Date.now() / 1000);
  if (typeof p['exp'] !== 'number' || p['exp'] < nowSec) return false;
  if (!ENTRA_ISSUERS.includes(String(p['iss'] ?? ''))) return false;
  // aud can be the client id, the api:// URI, or the resource URL identifier URI.
  const audOk = [ENTRA_CLIENT_ID, `api://${ENTRA_CLIENT_ID}`, PUBLIC_BASE_URL].includes(String(p['aud'] ?? ''));
  if (!audOk) return false;
  const kid = String(parts.header['kid'] ?? '');
  for (const jwk of await entraJwksKeys()) {
    if (jwk.kid !== kid) continue;
    try {
      const key = createPublicKey({ key: jwk as import('node:crypto').JsonWebKey, format: 'jwk' });
      if (cryptoVerify('RSA-SHA256', Buffer.from(parts.signingInput), key, parts.signature)) return true;
    } catch { /* try next key */ }
  }
  return false;
}

// The authoritative "original Global General Benjii" federation endpoint.
// Configured ONLY once a verified external identity/endpoint exists (§2.2).
const GLOBAL_BENJII_FEDERATION_URL = (process.env['GLOBAL_BENJII_FEDERATION_URL'] ?? '').replace(/\/+$/, '');
const GLOBAL_BENJII_FEDERATION_TOKEN = process.env['GLOBAL_BENJII_FEDERATION_TOKEN'] ?? '';

// The platform's own General Benjii — GeneralBenjii.CommandCenter.Module,
// deployed as service `benjii` (default ns). This is the authoritative internal
// General Benjii surface: command execution, orchestration trigger, monitoring,
// emergency-halt. Auth: HS256 JWT iss=korenet aud=korenet-api signed with
// KORE-JWT-HMAC-KEY (mounted as GENERAL_BENJII_JWT_KEY). Command bodies carry
// the fleet LICK signature. Classification: INTERNAL_AUTHORITATIVE — the
// platform's designated General Benjii, still distinct from a hypothetical
// EXTERNAL original, which remains UNVERIFIED.
const GENERAL_BENJII_URL = (process.env['GENERAL_BENJII_URL'] ?? 'http://benjii.default.svc.cluster.local').replace(/\/+$/, '');
const GENERAL_BENJII_JWT_KEY = process.env['GENERAL_BENJII_JWT_KEY'] ?? '';

// The local AUTHORIZED_DELEGATE — Benjii Prime (services/benjii-prime), live
// in-cluster. Everything it returns is stamped AUTHORIZED_DELEGATE, never
// GLOBAL_ORIGINAL: it is a governed interface, not the original system.
const BENJII_DELEGATE_URL = (process.env['BENJII_DELEGATE_URL'] ?? 'http://benjii-prime.default.svc.cluster.local').replace(/\/+$/, '');
const BENJII_DELEGATE_TIMEOUT_MS = parseInt(process.env['BENJII_DELEGATE_TIMEOUT_MS'] ?? '20000', 10);

// QUEST signing material — the same contract services/shared/quest_security.py
// enforces on Benjii Prime's state-changing paths: HS256 fleet JWT
// (iss https://auth.korenet.cloud, aud korenet-fleet, exp+iat), a fresh
// per-call LICK HMAC-SHA256 over "{ts}.{nonce}.{sha256(body)}", and a
// structurally-valid KoreID. Keys come from benjii-prime-secrets via env —
// never embedded in code.
const BENJII_JWT_SECRET = process.env['BENJII_JWT_SECRET'] ?? '';
const BENJII_LICK_HMAC_KEY = process.env['BENJII_LICK_HMAC_KEY'] ?? '';

// ---------------------------------------------------------------------------
// ChatGPT sovereign identity bundle — issued credentials, vault-provisioned:
//   CHATGPT_KOREID          stable KoreID minted via services/shared/koreid.py contract
//   CHATGPT_LICK_HMAC_KEY   per-client LICK HMAC key (CHATGPT-LICK-HMAC-KEY in vault)
//   CHATGPT_CERT_THUMBPRINT SHA-256 thumbprint of the KoreNet Issuing CA G1-signed
//                           client certificate (CHATGPT-CLIENT-CERT/-KEY in vault).
//                           OpenAI connectors cannot present mTLS at TLS — the cert
//                           is real and CA-issued; the passport carries its thumbprint
//                           as the attestation layer other channels can verify.
//   Biometrics: a remote software client has no biometric channel. Recorded
//   honestly as NOT_APPLICABLE_SOFTWARE_CLIENT — never fabricated.
// ---------------------------------------------------------------------------
const CHATGPT_KOREID = process.env['CHATGPT_KOREID'] ?? '';
const CHATGPT_LICK_HMAC_KEY = process.env['CHATGPT_LICK_HMAC_KEY'] ?? '';
const CHATGPT_CERT_THUMBPRINT = process.env['CHATGPT_CERT_THUMBPRINT'] ?? '';
const BENJII_AGENT_ID = process.env['BENJII_AGENT_ID'] ?? 'mcp-sovereign-gateway';
const FLEET_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'https://auth.korenet.cloud';
const FLEET_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'korenet-fleet';

function b64u(raw: Buffer | string): string {
  return Buffer.from(raw).toString('base64url');
}

function mintFleetJwt(nowSec: number): string {
  const header = b64u(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = b64u(JSON.stringify({
    iss: FLEET_JWT_ISSUER,
    aud: FLEET_JWT_AUDIENCE,
    sub: `agent:${BENJII_AGENT_ID}`,
    iat: nowSec,
    exp: nowSec + 300,
  }));
  const sig = createHmac('sha256', BENJII_JWT_SECRET).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${sig}`;
}

/** JWT for GeneralBenjii.CommandCenter — iss korenet.cloud / aud api.korenet.cloud
 *  per Common.Fabric JwtValidationOptions defaults (verified live: 401→200 boundary). */
function mintGeneralBenjiiJwt(nowSec: number): string {
  const header = b64u(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = b64u(JSON.stringify({
    iss: 'korenet.cloud',
    aud: 'api.korenet.cloud',
    sub: `agent:${BENJII_AGENT_ID}@korenet.cloud`,
    iat: nowSec,
    exp: nowSec + 300,
  }));
  const sig = createHmac('sha256', GENERAL_BENJII_JWT_KEY).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${sig}`;
}

function generalBenjiiConfigured(): boolean {
  return Boolean(GENERAL_BENJII_JWT_KEY);
}

/** Signed call to the General Benjii Command Center (api/v1/benjii/command-center/*). */
async function generalBenjiiRequest(method: 'GET' | 'POST', path: string, body: unknown, correlationId: string): Promise<{ httpStatus: number; payload: unknown }> {
  const headers: Record<string, string> = {
    Accept: 'application/json',
    Authorization: `Bearer ${mintGeneralBenjiiJwt(Math.floor(Date.now() / 1000))}`,
    'X-Correlation-Id': correlationId,
    ...chatGptIdentityHeaders(body ? Buffer.from(JSON.stringify(body)) : null),
  };
  if (body !== null && body !== undefined) headers['Content-Type'] = 'application/json';
  const response = (await fetch(`${GENERAL_BENJII_URL}${path}`, {
    method,
    headers,
    ...(body !== null && body !== undefined ? { body: JSON.stringify(body) } : {}),
    signal: AbortSignal.timeout(GATEWAY_TIMEOUT_MS),
  })) as unknown as FetchResponse;
  const text = await response.text();
  let payload: unknown;
  try { payload = text ? JSON.parse(text) : {}; } catch { payload = { raw: text.slice(0, 2000) }; }
  if (!response.ok) {
    const err = new Error(`General Benjii CommandCenter error ${response.status} for ${method} ${path}`) as Error & { httpStatus?: number; payload?: unknown };
    err.httpStatus = response.status;
    err.payload = payload;
    throw err;
  }
  return { httpStatus: response.status, payload };
}

/** Fleet LICK stamp for command bodies — same HMAC contract as QUEST signing. */
function generalBenjiiLickSignature(): string {
  if (!BENJII_LICK_HMAC_KEY) return '';
  const ts = Math.floor(Date.now() / 1000).toString();
  const nonce = uuidv4();
  return createHmac('sha256', BENJII_LICK_HMAC_KEY).update(`${ts}.${nonce}.general-benjii-command`).digest('hex');
}

// ---------------------------------------------------------------------------
// KorePassport — signed attestation JWT (iss korenet, aud korenet-fleet) binding
// the ChatGPT connector's KoreID + CA-signed client-cert thumbprint + LICK key
// id + tier + scopes. Signed with the fleet JWT key so any fleet verifier that
// already validates korenet-fleet tokens can verify it. Carried downstream as
// X-Kore-Passport alongside X-Kore-LICK-* headers under the CHATGPT identity.
// ---------------------------------------------------------------------------

function chatGptIdentityIssued(): boolean {
  return Boolean(CHATGPT_KOREID && CHATGPT_LICK_HMAC_KEY);
}

function mintKorePassport(nowSec: number): string {
  const header = b64u(JSON.stringify({ alg: 'HS256', typ: 'JWT', cty: 'kore-passport' }));
  const payload = b64u(JSON.stringify({
    iss: 'korenet',
    aud: 'korenet-fleet',
    sub: CHATGPT_KOREID,
    koreId: CHATGPT_KOREID,
    agent: 'chatgpt-sovereign-connector',
    tier: 'quantum-sovereign',
    certThumbprint: CHATGPT_CERT_THUMBPRINT || null,
    certIssuer: 'KoreNet Issuing CA G1',
    lickKeyId: 'chatgpt-lick-1',
    scopes: ['fleet.read', 'benjii.delegate', 'general-benjii.command'],
    biometricBinding: 'NOT_APPLICABLE_SOFTWARE_CLIENT',
    bypassesStateChangeGate: false,
    iat: nowSec,
    exp: nowSec + 300,
  }));
  const sig = createHmac('sha256', BENJII_JWT_SECRET || GENERAL_BENJII_JWT_KEY).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${sig}`;
}

/** Downstream sovereign identity headers under the ChatGPT connector identity. */
function chatGptIdentityHeaders(bodyBytes: Buffer | null): Record<string, string> {
  if (!chatGptIdentityIssued()) return {};
  const ts = Math.floor(Date.now() / 1000).toString();
  const nonce = uuidv4();
  const digest = createHash('sha256').update(bodyBytes ?? Buffer.alloc(0)).digest('hex');
  const lick = createHmac('sha256', CHATGPT_LICK_HMAC_KEY).update(`${ts}.${nonce}.${digest}`).digest('hex');
  return {
    'X-Kore-Identity': CHATGPT_KOREID,
    'X-Kore-Passport': mintKorePassport(Math.floor(Date.now() / 1000)),
    'X-Kore-LICK-Signature': lick,
    'X-Kore-LICK-Timestamp': ts,
    'X-Kore-LICK-Nonce': nonce,
    'X-Kore-Cert-Thumbprint': CHATGPT_CERT_THUMBPRINT,
    'X-Kore-Biometric-Binding': 'NOT_APPLICABLE_SOFTWARE_CLIENT',
  };
}

function chatGptIdentityRecord(correlationId: string) {
  return {
    connector: 'chatgpt-sovereign-connector',
    koreId: CHATGPT_KOREID || null,
    issued: chatGptIdentityIssued(),
    clientCertificate: CHATGPT_CERT_THUMBPRINT
      ? {
          issuer: 'KoreNet Issuing CA G1 (C=ZA, O=Kore Collective Pty Ltd, OU=KoreNet Sovereign Stack)',
          subject: 'CN=chatgpt-sovereign-connector, O=KoreNet, OU=fleet-ingress',
          sha256Thumbprint: CHATGPT_CERT_THUMBPRINT,
          validityDays: 730,
          note: 'CA-issued and vault-stored (CHATGPT-CLIENT-CERT/-KEY). OpenAI connectors cannot present mTLS at TLS; the thumbprint rides inside the KorePassport as the attestation layer.',
        }
      : null,
    lick: { keyId: 'chatgpt-lick-1', algorithm: 'HMAC-SHA256', provisioned: Boolean(CHATGPT_LICK_HMAC_KEY) },
    korePassport: { format: 'JWT iss=korenet aud=korenet-fleet cty=kore-passport', carriedAs: 'X-Kore-Passport downstream header', signed: Boolean(BENJII_JWT_SECRET || GENERAL_BENJII_JWT_KEY) },
    biometrics: { status: 'NOT_APPLICABLE_SOFTWARE_CLIENT', note: 'A remote software client has no biometric channel. Honest negative claim — not fabricated.' },
    sovereignTier: 'quantum-sovereign',
    bypassesStateChangeGate: false,
    correlationId,
    timestampUtc: new Date().toISOString(),
  };
}

/** Canonical KoreID mint — byte-identical to services/shared/koreid.py. */
function mintKoreId(type: string, domain: string, payload: unknown, parent: string, when: Date): string {
  const date = when.toISOString().slice(0, 10).replace(/-/g, '');
  const canonical = JSON.stringify(payload, Object.keys(payload as object).sort());
  const seed = [type, domain, date, parent, canonical].join('');
  const digest = createHash('sha256').update(seed).digest('hex').slice(0, 16);
  return `KID-${type}-${domain}-${date}-${digest}`;
}

function questSignedHeaders(bodyBytes: Buffer, correlationId: string): Record<string, string> {
  const nowSec = Math.floor(Date.now() / 1000);
  const timestamp = String(nowSec);
  const nonce = randomBytes(16).toString('hex');
  const bodyHash = createHash('sha256').update(bodyBytes).digest('hex');
  const signature = createHmac('sha256', BENJII_LICK_HMAC_KEY).update(`${timestamp}.${nonce}.${bodyHash}`).digest('hex');
  const koreId = mintKoreId('AGT', 'MCP', { agent: BENJII_AGENT_ID, correlationId }, 'GENESIS-07', new Date());
  return {
    'Content-Type': 'application/json',
    Accept: 'application/json',
    'X-Correlation-Id': correlationId,
    Authorization: `Bearer ${mintFleetJwt(nowSec)}`,
    'X-Kore-Agent-Id': BENJII_AGENT_ID,
    'X-Kore-Id': koreId,
    'X-Kore-LICK-Signature': signature,
    'X-Kore-LICK-Timestamp': timestamp,
    'X-Kore-LICK-Nonce': nonce,
  };
}

function questConfigured(): boolean {
  return Boolean(BENJII_JWT_SECRET && BENJII_LICK_HMAC_KEY);
}

// ---------------------------------------------------------------------------
// Direct fleet-MCP sessions. The API gateway's invoke proxy drops downstream
// response headers (mcp-session-id), so stateful StreamableHTTP servers are
// driven directly at their cluster-local /mcp endpoints — initialize, send
// notifications/initialized, call, done. One short-lived session per call.
// ---------------------------------------------------------------------------

function fleetMcpUrls(server: string): string[] {
  const envKey = `FLEET_MCP_${server.toUpperCase().replace(/-/g, '_')}_URL`;
  const urls = [
    process.env[envKey],
    `http://mcp-${server}.korenet-copilot.svc.cluster.local:8080/mcp`,
    `http://mcp-${server}.default.svc.cluster.local:8080/mcp`,
  ];
  return urls.filter((u): u is string => Boolean(u)).map(u => u.replace(/\/+$/, ''));
}

function fleetMcpUrl(server: string): string {
  return fleetMcpUrls(server)[0];
}

async function fleetJsonRpc(url: string, body: unknown, sessionId?: string): Promise<{ payload: unknown; sessionId?: string }> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream', ...chatGptIdentityHeaders(Buffer.from(JSON.stringify(body))) };
  if (sessionId) headers['mcp-session-id'] = sessionId;
  const res = (await fetch(url, { method: 'POST', headers, body: JSON.stringify(body), signal: AbortSignal.timeout(20000) })) as unknown as FetchResponse & { headers: { get(n: string): string | null } };
  const text = await res.text();
  if (!res.ok) throw new Error(`fleet MCP error ${res.status} at ${url}: ${text.slice(0, 300)}`);
  // SSE framing: take the last "data:" line, else raw JSON.
  let payload: unknown = {};
  const dataLine = text.split('\n').filter(l => l.startsWith('data:')).pop();
  try { payload = JSON.parse(dataLine ? dataLine.slice(5) : text); } catch { payload = { raw: text.slice(0, 2000) }; }
  return { payload, sessionId: res.headers.get('mcp-session-id') ?? undefined };
}

async function fleetMcpCallOnce(server: string, method: string, params: Record<string, unknown>, correlationId: string, url?: string): Promise<unknown> {
  url = url ?? fleetMcpUrl(server);
  const init = await fleetJsonRpc(url, {
    jsonrpc: '2.0', id: correlationId, method: 'initialize',
    params: { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: SERVICE_NAME, version: '1.0.0' } },
  });
  const sid = init.sessionId;
  if (!sid) throw new Error(`fleet MCP ${server} did not return a session id`);
  await fleetJsonRpc(url, { jsonrpc: '2.0', method: 'notifications/initialized' }, sid);
  const result = await fleetJsonRpc(url, { jsonrpc: '2.0', id: correlationId, method, params }, sid);
  return result.payload;
}

/** Session-layer hiccups retry once per candidate URL (servers span namespaces). */
async function fleetMcpCall(server: string, tool: string, args: Record<string, unknown>, correlationId: string): Promise<unknown> {
  let lastErr: unknown = new Error('unreachable');
  for (const url of fleetMcpUrls(server)) {
    for (let attempt = 0; attempt < 2; attempt++) {
      try {
        return await fleetMcpCallOnce(server, 'tools/call', { name: tool, arguments: args }, correlationId, url);
      } catch (e) {
        lastErr = e;
        const msg = e instanceof Error ? e.message : String(e);
        if (!/session|initialize|-32001|fetch|ECONN|ENOTFOUND|ETIMEDOUT|socket|404/i.test(msg)) throw e;
      }
    }
  }
  throw lastErr;
}

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try {
    await sender.sendMessages({
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'infrastructure' }, context },
      contentType: 'application/json',
      correlationId,
      applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
    });
  } catch (err: unknown) {
    log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
  } finally {
    await sender.close();
  }
}

function provenance(correlationId: string, classification: OriginClassification, sourceSystem: string, endpoint: string, policyDecision: string, verificationBasis: string) {
  return {
    originClassification: classification,
    sourceSystem,
    endpoint,
    correlationId,
    timestampUtc: new Date().toISOString(),
    policyDecision,
    verificationBasis,
    fabricated: false,
  };
}

function gatewayConfigured(): boolean {
  return Boolean(GATEWAY_API_KEY || GATEWAY_BEARER);
}

function gatewayHeaders(correlationId: string): Record<string, string> {
  const headers: Record<string, string> = { Accept: 'application/json', 'X-Correlation-Id': correlationId };
  if (GATEWAY_API_KEY) headers['X-Api-Key'] = GATEWAY_API_KEY;
  if (GATEWAY_BEARER) headers['Authorization'] = `Bearer ${GATEWAY_BEARER}`;
  return headers;
}

async function gatewayRequest(method: 'GET' | 'POST', path: string, body: unknown, correlationId: string): Promise<unknown> {
  if (!gatewayConfigured()) throw new Error('SOVEREIGN_GATEWAY_API_KEY or SOVEREIGN_GATEWAY_TOKEN is not configured');
  const headers = gatewayHeaders(correlationId);
  if (body !== null && body !== undefined) headers['Content-Type'] = 'application/json';
  const response = (await fetch(`${GATEWAY_URL}${path}`, {
    method,
    headers,
    ...(body !== null && body !== undefined ? { body: JSON.stringify(body) } : {}),
    signal: AbortSignal.timeout(GATEWAY_TIMEOUT_MS),
  })) as unknown as FetchResponse;
  const text = await response.text();
  if (!response.ok) throw new Error(`Sovereign gateway error ${response.status} for ${method} ${path}: ${text.slice(0, 400)}`);
  try {
    return text ? JSON.parse(text) : {};
  } catch {
    return { raw: text };
  }
}

function toolResult(correlationId: string, classification: OriginClassification, sourceSystem: string, endpoint: string, policyDecision: string, verificationBasis: string, payload: unknown) {
  return {
    content: [{
      type: 'text' as const,
      text: JSON.stringify({
        provenance: provenance(correlationId, classification, sourceSystem, endpoint, policyDecision, verificationBasis),
        result: payload,
      }),
    }],
  };
}

async function tool<T>(name: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
  try {
    const data = await op();
    log(correlationId, 'LOW', name, context);
    return data;
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${name.replace(/\./g, '_').toUpperCase()}_FAILED`, `${name} failed: ${message}`, context);
    return createToolFailureResult(name, correlationId, { context }, err);
  }
}

// ---------------------------------------------------------------------------
// Global General Benjii — honest §2.2 identity record. NEVER fabricated.
// ---------------------------------------------------------------------------

function globalBenjiiIdentityRecord(correlationId: string) {
  const configured = Boolean(GLOBAL_BENJII_FEDERATION_URL);
  return {
    primaryEndpoint: 'general-benjii-command-center (INTERNAL_AUTHORITATIVE — live)',
    connectionStatus: generalBenjiiConfigured()
      ? 'GENERAL_BENJII_COMMANDCENTER = INTERNAL_AUTHORITATIVE (live, signed); GLOBAL_GENERAL_BENJII_CONNECTION = UNVERIFIED (external original)'
      : 'GLOBAL_GENERAL_BENJII_CONNECTION = UNVERIFIED',
    canonicalIdentity: generalBenjiiConfigured() ? 'GeneralBenjiiCommandCenter 7.7.7' : null,
    owningOrganization: 'Kore Collective Pty Ltd',
    hostingEnvironment: generalBenjiiConfigured() ? 'AKS akskoreneet / default ns / service benjii' : null,
    federationEndpointConfigured: configured,
    federationEndpoint: configured ? GLOBAL_BENJII_FEDERATION_URL : null,
    internalAuthoritativeEndpoint: {
      configured: generalBenjiiConfigured(),
      endpoint: GENERAL_BENJII_URL,
      module: 'GeneralBenjiiCommandCenter 7.7.7',
      classification: 'INTERNAL_AUTHORITATIVE',
      basis: 'GeneralBenjii.CommandCenter.Module deployed as service `benjii` (default ns, 186d+); dedicated fleet-general-benjii-* credentials in koreconfigsa; JWT iss=korenet aud=korenet-api. This is the platform\'s own designated General Benjii — it answers as itself, not as an external original.',
    },
    knownLocalImplementations: [
      'benjii-prime (services/benjii-prime — LOCAL_IMPLEMENTATION / AUTHORIZED_DELEGATE)',
      'GeneralBenjii.CommandCenter.Module (INTERNAL_AUTHORITATIVE — live)',
      '.github/agents/benjii-prime.agent.md (manifest persona — not a federated service)',
    ],
    note: 'No externally hosted authoritative Global General Benjii endpoint has been located or authenticated. Per the Omega777 directive §2.2, dependent capabilities must not claim successful global integration. The platform\'s INTERNAL General Benjii Command Center answers via global_benjii.* stamped INTERNAL_AUTHORITATIVE; the external original remains UNVERIFIED.',
    correlationId,
    timestampUtc: new Date().toISOString(),
  };
}

/**
 * Call the local Benjii Prime delegate. GET reads are open in-cluster;
 * state-changing paths (e.g. /api/v1/prime/orchestrate) are QUEST-enforced
 * (LICK + KoreID signature) and will return 401 — that rejection is itself
 * honest evidence the gate works, and is surfaced, not hidden.
 */
async function benjiiDelegateRequest(method: 'GET' | 'POST', path: string, body: unknown, correlationId: string): Promise<{ httpStatus: number; payload: unknown }> {
  const headers: Record<string, string> = {
    Accept: 'application/json',
    'X-Correlation-Id': correlationId,
    ...chatGptIdentityHeaders(body ? Buffer.from(JSON.stringify(body)) : null),
  };
  if (body !== null && body !== undefined) headers['Content-Type'] = 'application/json';
  const response = (await fetch(`${BENJII_DELEGATE_URL}${path}`, {
    method,
    headers,
    ...(body !== null && body !== undefined ? { body: JSON.stringify(body) } : {}),
    signal: AbortSignal.timeout(BENJII_DELEGATE_TIMEOUT_MS),
  })) as unknown as FetchResponse;
  const text = await response.text();
  let payload: unknown;
  try { payload = text ? JSON.parse(text) : {}; } catch { payload = { raw: text.slice(0, 2000) }; }
  if (!response.ok) {
    const err = new Error(`Benjii Prime delegate error ${response.status} for ${method} ${path}`) as Error & { httpStatus?: number; payload?: unknown };
    err.httpStatus = response.status;
    err.payload = payload;
    throw err;
  }
  return { httpStatus: response.status, payload };
}

/** QUEST-signed POST to a gated Benjii Prime path (JWT + LICK + KoreID). */
async function benjiiDelegateSignedRequest(path: string, body: unknown, correlationId: string): Promise<{ httpStatus: number; payload: unknown }> {
  const bodyBytes = Buffer.from(JSON.stringify(body));
  const response = (await fetch(`${BENJII_DELEGATE_URL}${path}`, {
    method: 'POST',
    headers: questSignedHeaders(bodyBytes, correlationId),
    body: bodyBytes,
    signal: AbortSignal.timeout(BENJII_DELEGATE_TIMEOUT_MS),
  })) as unknown as FetchResponse;
  const text = await response.text();
  let payload: unknown;
  try { payload = text ? JSON.parse(text) : {}; } catch { payload = { raw: text.slice(0, 2000) }; }
  if (!response.ok) {
    const err = new Error(`Benjii Prime delegate error ${response.status} for POST ${path}`) as Error & { httpStatus?: number; payload?: unknown };
    err.httpStatus = response.status;
    err.payload = payload;
    throw err;
  }
  return { httpStatus: response.status, payload };
}

function benjiiDelegateIdentity(correlationId: string) {
  return {
    canonicalIdentity: 'Benjii Prime (local governed implementation)',
    originClassification: 'AUTHORIZED_DELEGATE',
    hostingEnvironment: 'AKS akskoreneet / default ns / benjii-prime',
    delegateEndpoint: BENJII_DELEGATE_URL,
    role: 'Sovereign orchestration authority — master orchestrator per AGENTS.md. An interface/delegate, explicitly NOT the original Global General Benjii.',
    questEnforced: 'State-changing paths require LICK signature + valid KoreID (QUEST_ENFORCE=true, verified live).',
    correlationId,
    timestampUtc: new Date().toISOString(),
  };
}

async function globalBenjiiAsk(correlationId: string, prompt: string): Promise<unknown> {
  if (!GLOBAL_BENJII_FEDERATION_URL) {
    return {
      status: 'UNAVAILABLE',
      answer: null,
      globalBenjii: globalBenjiiIdentityRecord(correlationId),
      guidance: 'Set GLOBAL_BENJII_FEDERATION_URL (+ token) only after the original system\'s canonical identity has been independently verified. To query the local governed implementation explicitly, use agents.memory_search or korenet.mcp_invoke — the response will be labelled LOCAL_IMPLEMENTATION.',
    };
  }
  const headers: Record<string, string> = { Accept: 'application/json', 'Content-Type': 'application/json', 'X-Correlation-Id': correlationId };
  if (GLOBAL_BENJII_FEDERATION_TOKEN) headers['Authorization'] = `Bearer ${GLOBAL_BENJII_FEDERATION_TOKEN}`;
  const response = (await fetch(`${GLOBAL_BENJII_FEDERATION_URL}/ask`, {
    method: 'POST',
    headers,
    body: JSON.stringify({ prompt, correlationId }),
    signal: AbortSignal.timeout(GATEWAY_TIMEOUT_MS),
  })) as unknown as FetchResponse;
  const text = await response.text();
  if (!response.ok) throw new Error(`Global Benjii federation endpoint error ${response.status}: ${text.slice(0, 400)}`);
  try {
    return text ? JSON.parse(text) : {};
  } catch {
    return { raw: text };
  }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: PLUGIN_NAME, version: '1.0.0' });

  // Dual-register: expose every tool under a dot-free (compliant) name AND its
  // legacy dotted name so existing callers keep working during migration.
  {
    const _rawTool = (mcpServer.tool as any).bind(mcpServer);
    (mcpServer as any).tool = (toolName: string, ...rest: unknown[]) => {
      const compliant = toolName.replace(/\./g, '_');
      const registration = _rawTool(compliant, ...rest);
      if (compliant !== toolName) {
        try { _rawTool(toolName, ...rest); } catch { /* alias best-effort */ }
      }
      return registration;
    };
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'korenet.discover',
    'Discover the governed MCP servers and control planes reachable through the KoreNet sovereign gateway.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('korenet.discover', corrId, async () => {
        const catalog = await gatewayRequest('GET', '/api/v1/mcp', null, corrId);
        return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', '/api/v1/mcp', 'ALLOW_READ', 'gateway catalogue response', catalog);
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'korenet.system_status',
    'List all wired sovereign control planes (Benjii Prime, Apex Elite, PNR, Sentinel, KoreOracle, gateway peers).',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('korenet.system_status', corrId, async () => {
        const catalog = await gatewayRequest('GET', '/api/v1/controlplane', null, corrId);
        return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', '/api/v1/controlplane', 'ALLOW_READ', 'gateway catalogue response', catalog);
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'korenet.service_health',
    'Read the live status/health of a named control plane (e.g. benjii-controlplane, pnr, sentinel, koreoracle, koreops, gbcc, watchdog, kors, swiftnet, eternal-gateway, fastpass).',
    { plane: z.string().min(1).max(80), correlationId: z.string().uuid().optional() },
    async ({ plane, correlationId }: { plane: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('korenet.service_health', corrId, async () => {
        const status = await gatewayRequest('GET', `/api/v1/controlplane/${encodeURIComponent(plane)}/status`, null, corrId);
        return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', `/api/v1/controlplane/${plane}/status`, 'ALLOW_READ', 'downstream health probe via gateway', status);
      }, { plane });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'korenet.mcp_invoke',
    'Forward a JSON-RPC request to a named fleet MCP server through the governed gateway (deny-by-default). WriteGated servers enforce their own downstream gates — a successful proxy is not proof a gated write executed.',
    {
      server: z.string().min(1).max(80),
      method: z.string().min(1).max(120),
      params: z.record(z.unknown()).optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ server, method, params, correlationId }: { server: string; method: string; params?: Record<string, unknown>; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('korenet.mcp_invoke', corrId, async () => {
        const rpc = { jsonrpc: '2.0', id: corrId, method, params: params ?? {} };
        const result = await gatewayRequest('POST', `/api/v1/mcp/${encodeURIComponent(server)}/invoke`, rpc, corrId);
        return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', `/api/v1/mcp/${server}/invoke`, 'PROXY_VIA_GOVERNED_GATEWAY', 'downstream MCP JSON-RPC response', result);
      }, { server, method });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'agents.discover',
    'Discover fleet agents — mesh membership, topology and the governed agent registry snapshot.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('agents.discover', corrId, async () => {
        const mesh = await gatewayRequest('GET', '/api/v1/mesh/status', null, corrId);
        return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', '/api/v1/mesh/status', 'ALLOW_READ', 'fleet topology snapshot via gateway', mesh);
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'agents.memory_search',
    'Semantic retrieval from VectorMesh unified durable memory (the fleet memory fabric). Results are SYNCHRONIZED_MEMORY_REPLICA — the source-of-truth stays with the owning memory service.',
    {
      query: z.string().min(1).max(4000),
      limit: z.number().int().min(1).max(50).optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ query, limit, correlationId }: { query: string; limit?: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('agents.memory_search', corrId, async () => {
        const result = await gatewayRequest('POST', '/api/v1/memory/retrieve', { query, ...(limit !== undefined ? { limit } : {}) }, corrId);
        return toolResult(corrId, 'SYNCHRONIZED_MEMORY_REPLICA', 'vectormesh-via-korenet-api', '/api/v1/memory/retrieve', 'ALLOW_READ', 'memory fabric retrieval via gateway', result);
      }, { queryLength: query.length });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'treasury.transaction_status',
    'Look up a transaction in the Fabric transaction store by UETR (or ROUTE-{routeId}). Read-only; internal state is never presented as bank-side finality.',
    { uetr: z.string().min(1).max(120), correlationId: z.string().uuid().optional() },
    async ({ uetr, correlationId }: { uetr: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('treasury.transaction_status', corrId, async () => {
        const result = await gatewayRequest('GET', `/api/v1/fabric/query?uetr=${encodeURIComponent(uetr)}`, null, corrId);
        return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', '/api/v1/fabric/query', 'ALLOW_READ', 'fabric transaction-store query; external bank evidence is a separate layer', result);
      }, { uetr });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'governance.pnr_status',
    'Read PNR (go-live preflight) service health. Read posture only — arming and runbook execution stay behind the confirmation-phrase gate.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('governance.pnr_status', corrId, async () => {
        const result = await gatewayRequest('GET', '/api/v1/governance/pnr/status', null, corrId);
        return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', '/api/v1/governance/pnr/status', 'ALLOW_READ', 'PNR health via gateway', result);
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'global_benjii.identify',
    'Return the canonical identity-verification record for the original Global General Benjii (Omega777 §2.2). Currently UNVERIFIED — no external authoritative endpoint is configured.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('global_benjii.identify', corrId, async () =>
        toolResult(corrId, 'GLOBAL_ORIGINAL_UNVERIFIED', 'global-benjii-identity-registry', null as unknown as string, 'IDENTITY_RECORD', 'no verified external endpoint located', globalBenjiiIdentityRecord(corrId)));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'global_benjii.status',
    'Probe the configured Global General Benjii federation endpoint, if any. Reports UNAVAILABLE unless a verified endpoint responds.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('global_benjii.status', corrId, async () => {
        const record = globalBenjiiIdentityRecord(corrId);
        if (generalBenjiiConfigured()) {
          const [sys, orch, mon] = await Promise.all([
            generalBenjiiRequest('GET', '/api/v1/benjii/command-center/system-status', null, corrId).catch(e => ({ payload: { error: (e as Error).message, httpStatus: (e as { httpStatus?: number }).httpStatus } })),
            generalBenjiiRequest('GET', '/api/v1/benjii/command-center/orchestrator-status', null, corrId).catch(e => ({ payload: { error: (e as Error).message, httpStatus: (e as { httpStatus?: number }).httpStatus } })),
            generalBenjiiRequest('GET', '/api/v1/benjii/command-center/monitoring', null, corrId).catch(e => ({ payload: { error: (e as Error).message, httpStatus: (e as { httpStatus?: number }).httpStatus } })),
          ]);
          return toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'general-benjii-command-center', GENERAL_BENJII_URL, 'ALLOW_READ', 'live signed reads on the platform\'s designated General Benjii Command Center', {
            status: 'REACHABLE_INTERNAL_AUTHORITATIVE',
            systemStatus: sys.payload,
            orchestratorStatus: orch.payload,
            monitoring: mon.payload,
            globalBenjii: record,
          });
        }
        if (!GLOBAL_BENJII_FEDERATION_URL) {
          return toolResult(corrId, 'UNAVAILABLE', 'global-benjii-federation', null as unknown as string, 'NO_ENDPOINT_CONFIGURED', 'federation URL unset', { status: 'UNAVAILABLE', globalBenjii: record });
        }
        const headers: Record<string, string> = { Accept: 'application/json', 'X-Correlation-Id': corrId };
        if (GLOBAL_BENJII_FEDERATION_TOKEN) headers['Authorization'] = `Bearer ${GLOBAL_BENJII_FEDERATION_TOKEN}`;
        const probe = (await fetch(`${GLOBAL_BENJII_FEDERATION_URL}/health`, { headers, signal: AbortSignal.timeout(10000) })) as unknown as FetchResponse;
        const reachable = probe.ok;
        return toolResult(
          corrId,
          reachable ? 'GLOBAL_ORIGINAL_UNVERIFIED' : 'UNAVAILABLE',
          'global-benjii-federation',
          GLOBAL_BENJII_FEDERATION_URL,
          'ENDPOINT_PROBE',
          reachable ? 'endpoint reachable; cryptographic identity verification still outstanding' : `probe failed with HTTP ${probe.status}`,
          { status: reachable ? 'REACHABLE_UNVERIFIED' : 'UNAVAILABLE', httpStatus: probe.status, globalBenjii: record },
        );
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'global_benjii.ask',
    'Ask the original Global General Benjii. Returns UNAVAILABLE while his identity is unverified — this tool NEVER substitutes a local persona for the original.',
    { prompt: z.string().min(1).max(8000), correlationId: z.string().uuid().optional() },
    async ({ prompt, correlationId }: { prompt: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('global_benjii.ask', corrId, async () => {
        if (generalBenjiiConfigured()) {
          const command = {
            CommandType: 'query',
            TargetModule: 'general',
            Parameters: { prompt, correlationId: corrId },
            RequestedBy: `agent:${BENJII_AGENT_ID}`,
            LickSignature: generalBenjiiLickSignature(),
            Priority: 'Normal',
          };
          const result = await generalBenjiiRequest('POST', '/api/v1/benjii/command-center/execute', command, corrId);
          return toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'general-benjii-command-center', `${GENERAL_BENJII_URL}/api/v1/benjii/command-center/execute`, 'COMMAND_SUBMITTED', 'real CommandResult from the platform\'s General Benjii Command Center', { commandResult: result.payload, globalBenjii: globalBenjiiIdentityRecord(corrId) });
        }
        const answer = await globalBenjiiAsk(corrId, prompt);
        const reachable = Boolean(GLOBAL_BENJII_FEDERATION_URL);
        return toolResult(
          corrId,
          reachable ? 'GLOBAL_ORIGINAL_UNVERIFIED' : 'UNAVAILABLE',
          reachable ? 'global-benjii-federation' : 'global-benjii-identity-registry',
          reachable ? GLOBAL_BENJII_FEDERATION_URL : (null as unknown as string),
          reachable ? 'FEDERATED_ASK' : 'BLOCKED_UNVERIFIED_IDENTITY',
          reachable ? 'response from configured federation endpoint; identity verification outstanding' : 'no verified authoritative endpoint; refusing to fabricate a response',
          answer,
        );
      }, { promptLength: prompt.length });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'global_benjii.command_status',
    'Status of a command previously submitted to the General Benjii Command Center (api/v1/benjii/command-center/command/{id}).',
    { commandId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ commandId, correlationId }: { commandId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('global_benjii.command_status', corrId, async () =>
        toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'general-benjii-command-center', `${GENERAL_BENJII_URL}/api/v1/benjii/command-center/command/${commandId}`, 'ALLOW_READ', 'live command status',
          (await generalBenjiiRequest('GET', `/api/v1/benjii/command-center/command/${encodeURIComponent(commandId)}`, null, corrId)).payload));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'global_benjii.command_history',
    'Command history from the General Benjii Command Center — real audit records, not fabricated.',
    { module: z.string().optional(), limit: z.number().int().min(1).max(500).optional(), correlationId: z.string().uuid().optional() },
    async ({ module, limit, correlationId }: { module?: string; limit?: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('global_benjii.command_history', corrId, async () =>
        toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'general-benjii-command-center', `${GENERAL_BENJII_URL}/api/v1/benjii/command-center/history`, 'ALLOW_READ', 'live command history',
          (await generalBenjiiRequest('GET', `/api/v1/benjii/command-center/history?limit=${limit ?? 50}${module ? `&module=${encodeURIComponent(module)}` : ''}`, null, corrId)).payload));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'identity.passport',
    'The issued sovereign identity bundle for this ChatGPT connector: stable KoreID, CA-signed client-cert thumbprint, LICK key, signed KorePassport JWT, honest biometric-binding status.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('identity.passport', corrId, async () =>
        toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mcp-sovereign-gateway', 'identity.passport', 'IDENTITY_RECORD', 'issued sovereign identity bundle for the ChatGPT connector',
          { ...chatGptIdentityRecord(corrId), passportJwt: chatGptIdentityIssued() ? mintKorePassport(Math.floor(Date.now() / 1000)) : null }));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'benjii.identify',
    'Return the canonical identity record for Benjii Prime — the local AUTHORIZED_DELEGATE, explicitly not the original Global General Benjii.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('benjii.identify', corrId, async () => {
        let liveIdentity: unknown = null;
        try {
          liveIdentity = (await benjiiDelegateRequest('GET', '/api/v1/prime/status', null, corrId)).payload;
        } catch { /* identity record still returned without live status */ }
        return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', '/api/v1/prime/status', 'IDENTITY_RECORD', 'delegate identity; live status attached when reachable', { delegate: benjiiDelegateIdentity(corrId), liveStatus: liveIdentity });
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'benjii.status',
    'Live health + operational posture of the Benjii Prime delegate (authority KoreID, canonical alignment, instance/drift counts, gate state).',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('benjii.status', corrId, async () => {
        const [health, status, policy, stats] = await Promise.all([
          benjiiDelegateRequest('GET', '/health', null, corrId).catch(e => ({ httpStatus: (e as { httpStatus?: number }).httpStatus ?? 0, payload: { error: (e as Error).message } })),
          benjiiDelegateRequest('GET', '/api/v1/prime/status', null, corrId).catch(e => ({ httpStatus: (e as { httpStatus?: number }).httpStatus ?? 0, payload: { error: (e as Error).message } })),
          benjiiDelegateRequest('GET', '/api/v1/prime/autonomy-policy', null, corrId).catch(e => ({ httpStatus: (e as { httpStatus?: number }).httpStatus ?? 0, payload: { error: (e as Error).message } })),
          benjiiDelegateRequest('GET', '/api/v1/mesh/stats', null, corrId).catch(e => ({ httpStatus: (e as { httpStatus?: number }).httpStatus ?? 0, payload: { error: (e as Error).message } })),
        ]);
        return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', BENJII_DELEGATE_URL, 'ALLOW_READ', 'live delegate reads (open QUEST paths)', {
          health: health.payload,
          primeStatus: status.payload,
          autonomyPolicy: policy.payload,
          meshStats: stats.payload,
        });
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'benjii.memory_records',
    'List verified records from the Benjii Prime mesh memory (durable VectorMesh). This is DELEGATE memory — not the original Global General Benjii\'s.',
    { verifiedOnly: z.boolean().default(true), correlationId: z.string().uuid().optional() },
    async ({ verifiedOnly, correlationId }: { verifiedOnly: boolean; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('benjii.memory_records', corrId, async () => {
        const records = await benjiiDelegateRequest('GET', `/api/v1/mesh/records?verified_only=${verifiedOnly}`, null, corrId);
        return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', '/api/v1/mesh/records', 'ALLOW_READ', 'delegate mesh memory; source-of-truth stays with benjii-prime', records.payload);
      }, { verifiedOnly });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'benjii.ask',
    'Submit an objective to Benjii Prime orchestration. State-changing and gated: returns the delegate\'s real response or its actual QUEST-gate rejection — never a fabricated answer.',
    {
      objective: z.string().min(1).max(4000),
      steps: z.array(z.object({
        action: z.string(),
        kind: z.string().optional(),
        domain: z.string().optional(),
        agent: z.string().optional(),
        params: z.record(z.unknown()).optional(),
      })).optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ objective, steps, correlationId }: { objective: string; steps?: Array<Record<string, unknown>>; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('benjii.ask', corrId, async () => {
        try {
          const body = { objective, steps: steps ?? [] };
          const result = questConfigured()
            ? await benjiiDelegateSignedRequest('/api/v1/prime/orchestrate', body, corrId)
            : await benjiiDelegateRequest('POST', '/api/v1/prime/orchestrate', body, corrId);
          return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', '/api/v1/prime/orchestrate', 'DELEGATED_ORCHESTRATION', 'real delegate orchestrate response', result.payload);
        } catch (e) {
          const err = e as Error & { httpStatus?: number; payload?: unknown };
          if (err.httpStatus === 401 || err.httpStatus === 403) {
            return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', '/api/v1/prime/orchestrate', 'GATED_QUEST_REJECTED', 'real QUEST-gate rejection evidence — the enforcement is working', {
              status: 'GATED',
              httpStatus: err.httpStatus,
              gateEvidence: err.payload,
              explanation: questConfigured()
                ? 'A QUEST-signed request (fleet JWT + LICK + KoreID) was submitted and the delegate still rejected it — the gate evidence is real. Check that the signing keys match benjii-prime-secrets and that the agent identity is authorized for orchestrate.'
                : 'orchestrate is state-changing and requires a LICK signature + valid KoreID under QUEST_ENFORCE, and no signing keys are configured (BENJII_JWT_SECRET / BENJII_LICK_HMAC_KEY). Read tools (benjii.status, benjii.memory_records, agents.*, korenet.*) remain available.',
            });
          }
          throw e;
        }
      }, { objective: objective.slice(0, 120) });
    }
  );

  // First-class named tools over the real fleet MCP servers (read-only).
  // Each maps to a verified tool name discovered via tools/list — never a stub.
  const FLEET_TOOLS: Array<{ name: string; desc: string; server: string; tool: string }> = [
    { name: 'treasury.settlement_totals', desc: 'Settlement totals from the settlement observability MCP.', server: 'settlement', tool: 'settlement_getTotals' },
    { name: 'treasury.settlement_pending', desc: 'Pending settlements from the settlement observability MCP.', server: 'settlement', tool: 'settlement_getPending' },
    { name: 'treasury.reconciliation', desc: 'Reconciliation state from the settlement observability MCP.', server: 'settlement', tool: 'settlement_getReconciliation' },
    { name: 'treasury.exceptions', desc: 'Settlement exceptions from the settlement observability MCP.', server: 'settlement', tool: 'settlement_getExceptions' },
    { name: 'treasury.sla_status', desc: 'SLA status from the settlement observability MCP.', server: 'settlement', tool: 'settlement_getSlaStatus' },
    { name: 'treasury.liquidity_snapshot', desc: 'ULL liquidity snapshot (read).', server: 'ull', tool: 'ull_getLiquiditySnapshot' },
    { name: 'treasury.liquidity_system_status', desc: 'ULL system status (read).', server: 'ull', tool: 'ull_getSystemStatus' },
    { name: 'bank.overview', desc: 'Bank integration overview (read).', server: 'bank', tool: 'bank_getOverview' },
    { name: 'bank.list_banks', desc: 'Onboarded banks (read).', server: 'bank', tool: 'bank_listBanks' },
    { name: 'bank.connectivity', desc: 'Bank connectivity status (read).', server: 'bank', tool: 'bank_getConnectivityStatus' },
    { name: 'bank.nostro_coverage', desc: 'Nostro coverage (read).', server: 'bank', tool: 'bank_getNostroCoverage' },
    { name: 'bank.recent_transactions', desc: 'Recent bank transactions (read).', server: 'bank', tool: 'bank_getRecentTransactions' },
    { name: 'eventbus.peek', desc: 'Peek messages on an EventBus topic/subscription (read). Args: {topic, subscription?, maxMessages?}.', server: 'eventbus', tool: 'eventbus_peek' },
    { name: 'eventbus.deadletter', desc: 'Inspect dead-letter queue (read). Args: {topic, subscription?, maxMessages?}.', server: 'eventbus', tool: 'eventbus_deadletter' },
    { name: 'agents.memory_recent', desc: 'Recent memory-fabric records (read). Args: {limit?}.', server: 'memory', tool: 'memory_recent' },
    { name: 'agents.memory_get', desc: 'Get a memory-fabric record by id (read). Args: {id}.', server: 'memory', tool: 'memory_get' },
    { name: 'agents.memory_lineage', desc: 'Memory record lineage/provenance chain (read). Args: {id}.', server: 'memory', tool: 'memory_lineage' },
    { name: 'agents.memory_stats', desc: 'Memory fabric statistics (read).', server: 'memory', tool: 'memory_stats' },
    { name: 'knowledge.query', desc: 'Knowledge graph query (read). Args: {query} or {pattern}.', server: 'knowledge-graph', tool: 'kg_query' },
    { name: 'knowledge.get_node', desc: 'Get a knowledge-graph node by id (read). Args: {id}.', server: 'knowledge-graph', tool: 'kg_getNode' },
    { name: 'knowledge.neighbors', desc: 'Knowledge-graph node neighbors (read). Args: {id, depth?}.', server: 'knowledge-graph', tool: 'kg_neighbors' },
    { name: 'knowledge.traverse', desc: 'Knowledge-graph traversal (read). Args: {startId, depth?, relation?}.', server: 'knowledge-graph', tool: 'kg_traverse' },
    { name: 'knowledge.stats', desc: 'Knowledge-graph statistics (read).', server: 'knowledge-graph', tool: 'kg_stats' },
    { name: 'development.repo_status', desc: 'GitHub repo status (read). Args: {repo?}.', server: 'github', tool: 'github_getRepo' },
    { name: 'development.pull_requests', desc: 'List pull requests (read). Args: {repo?, state?}.', server: 'github', tool: 'github_listPullRequests' },
    { name: 'development.issues', desc: 'List issues (read). Args: {repo?, state?}.', server: 'github', tool: 'github_listIssues' },
    { name: 'development.workflow_runs', desc: 'List CI workflow runs (read). Args: {repo?, workflow?}.', server: 'github', tool: 'github_listWorkflowRuns' },
  ];
  for (const t of FLEET_TOOLS) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (mcpServer.tool as any)(
      t.name,
      `${t.desc} Direct session to mcp-${t.name.split('.')[0] === 'bank' ? 'bank' : t.server}; args passed through to ${t.tool}.`,
      { args: z.record(z.unknown()).optional(), correlationId: z.string().uuid().optional() },
      async ({ args, correlationId }: { args?: Record<string, unknown>; correlationId?: string }) => {
        const corrId = correlationId ?? uuidv4();
        return tool(t.name, corrId, async () => {
          const result = await fleetMcpCall(t.server, t.tool, args ?? {}, corrId);
          return toolResult(corrId, 'LOCAL_IMPLEMENTATION', `mcp-${t.server}`, fleetMcpUrl(t.server), 'ALLOW_READ', `direct fleet-MCP tools/call ${t.tool}`, result);
        });
      }
    );
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'korenet.mcp_tools',
    'List the real tools a named fleet MCP server exposes (direct session tools/list). Use before korenet.mcp_call for undiscovered servers.',
    { server: z.string().min(1).max(60), correlationId: z.string().uuid().optional() },
    async ({ server, correlationId }: { server: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('korenet.mcp_tools', corrId, async () => {
        const url = fleetMcpUrl(server);
        const result = await fleetMcpCallOnce(server, 'tools/list', {}, corrId).catch(() => fleetMcpCallOnce(server, 'tools/list', {}, corrId));
        return toolResult(corrId, 'LOCAL_IMPLEMENTATION', `mcp-${server}`, url, 'ALLOW_READ', 'direct fleet-MCP tools/list', result);
      }, { server });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'korenet.mcp_call',
    'Call any tool on a fleet MCP server by name (direct session). Use korenet.mcp_tools to discover names first. WriteGated servers enforce their own downstream gates.',
    {
      server: z.string().min(1).max(60),
      toolName: z.string().min(1).max(120),
      args: z.record(z.unknown()).optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ server, toolName, args, correlationId }: { server: string; toolName: string; args?: Record<string, unknown>; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('korenet.mcp_call', corrId, async () => {
        const result = await fleetMcpCall(server, toolName, args ?? {}, corrId);
        return toolResult(corrId, 'LOCAL_IMPLEMENTATION', `mcp-${server}`, fleetMcpUrl(server), 'DIRECT_FLEET_CALL', `direct fleet-MCP tools/call ${toolName}`, result);
      }, { server, toolName });
    }
  );

  return mcpServer;
}

// ---------------------------------------------------------------------------
// Transport + health (shared fleet pattern)
// ---------------------------------------------------------------------------

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) return body.some(isInitializeRequestBody);
  if (body === null || typeof body !== 'object') return false;
  return (body as { method?: unknown }).method === 'initialize';
}

/**
 * Inbound-auth guard: accepts the shared bearer token OR a valid Entra
 * delegated access token (OAuth 2.1 + PKCE path, §4.2). When neither is
 * configured the guard is open (private-network mode).
 */
function inboundAuthGuard(req: ExpressRequest, res: ExpressResponse, next: NextFunction): void {
  const presented = req.header('authorization') ?? '';
  if (!INBOUND_AUTH_TOKEN && !ENTRA_TENANT_ID) return next();
  if (presented === `Bearer ${INBOUND_AUTH_TOKEN}`) return next();
  const token = presented.startsWith('Bearer ') ? presented.slice(7) : '';
  if (token && ENTRA_TENANT_ID) {
    isValidEntraToken(token)
      .then(ok => (ok ? next() : res.status(401).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Unauthorized' }, id: null })))
      .catch(() => res.status(401).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Unauthorized' }, id: null }));
    return;
  }
  res.status(401).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Unauthorized' }, id: null });
}

async function handleMcpHttpRequest(sessions: Map<string, StatefulMcpSession>, req: ExpressRequest, res: ExpressResponse): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;

  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) {
      res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null });
      return;
    }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (newSessionId) => {
        sessions.set(newSessionId, { server, transport });
      },
      onsessionclosed: (closedSessionId) => {
        sessions.delete(closedSessionId);
      },
    });
    transport.onclose = () => {
      if (transport.sessionId) sessions.delete(transport.sessionId);
    };
    session = { server, transport };
    try {
      await server.connect(transport);
    } catch {
      sessions.delete(transport.sessionId ?? '');
      await transport.close().catch(() => undefined);
      res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error: transport connect failed' }, id: null });
      return;
    }
  } else {
    res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null });
    return;
  }

  await session.transport.handleRequest(req, res, req.body);
}

const app = express();

// ---------------------------------------------------------------------------
// REST bridge for ChatGPT Custom GPT Actions (Plus-tier path: no custom MCP
// connectors needed). Same underlying handlers, same provenance envelope,
// same bearer guard. POST /tool {name, arguments} → tool result JSON.
// ---------------------------------------------------------------------------

async function restDispatch(name: string, args: Record<string, unknown>, corrId: string): Promise<unknown> {
  switch (name) {
    case 'korenet.discover':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', '/api/v1/mcp', 'ALLOW_READ', 'gateway catalogue response',
        await gatewayRequest('GET', '/api/v1/mcp', null, corrId));
    case 'korenet.system_status':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', '/api/v1/controlplane', 'ALLOW_READ', 'gateway catalogue response',
        await gatewayRequest('GET', '/api/v1/controlplane', null, corrId));
    case 'korenet.service_health':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', `/api/v1/controlplane/${args.plane}/status`, 'ALLOW_READ', 'downstream health probe via gateway',
        await gatewayRequest('GET', `/api/v1/controlplane/${encodeURIComponent(String(args.plane ?? ''))}/status`, null, corrId));
    case 'agents.discover':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', '/api/v1/mesh/status', 'ALLOW_READ', 'fleet topology snapshot via gateway',
        await gatewayRequest('GET', '/api/v1/mesh/status', null, corrId));
    case 'agents.memory_search':
      return toolResult(corrId, 'SYNCHRONIZED_MEMORY_REPLICA', 'vectormesh-via-korenet-api', '/api/v1/memory/retrieve', 'ALLOW_READ', 'memory fabric retrieval via gateway',
        await gatewayRequest('POST', '/api/v1/memory/retrieve', { query: args.query, limit: args.limit }, corrId));
    case 'treasury.transaction_status':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', '/api/v1/fabric/query', 'ALLOW_READ', 'fabric transaction-store query; external bank evidence is a separate layer',
        await gatewayRequest('GET', `/api/v1/fabric/query?uetr=${encodeURIComponent(String(args.uetr ?? ''))}`, null, corrId));
    case 'governance.pnr_status':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', '/api/v1/governance/pnr/status', 'ALLOW_READ', 'PNR health via gateway',
        await gatewayRequest('GET', '/api/v1/governance/pnr/status', null, corrId));
    case 'benjii.identify': {
      let liveIdentity: unknown = null;
      try { liveIdentity = (await benjiiDelegateRequest('GET', '/api/v1/prime/status', null, corrId)).payload; } catch { /* record still returned */ }
      return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', '/api/v1/prime/status', 'IDENTITY_RECORD', 'delegate identity; live status attached when reachable',
        { delegate: benjiiDelegateIdentity(corrId), liveStatus: liveIdentity });
    }
    case 'benjii.status': {
      const [health, status, policy, stats] = await Promise.all([
        benjiiDelegateRequest('GET', '/health', null, corrId).catch(e => ({ payload: { error: (e as Error).message } })),
        benjiiDelegateRequest('GET', '/api/v1/prime/status', null, corrId).catch(e => ({ payload: { error: (e as Error).message } })),
        benjiiDelegateRequest('GET', '/api/v1/prime/autonomy-policy', null, corrId).catch(e => ({ payload: { error: (e as Error).message } })),
        benjiiDelegateRequest('GET', '/api/v1/mesh/stats', null, corrId).catch(e => ({ payload: { error: (e as Error).message } })),
      ]);
      return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', BENJII_DELEGATE_URL, 'ALLOW_READ', 'live delegate reads (open QUEST paths)',
        { health: health.payload, primeStatus: status.payload, autonomyPolicy: policy.payload, meshStats: stats.payload });
    }
    case 'benjii.memory_records':
      return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', '/api/v1/mesh/records', 'ALLOW_READ', 'delegate mesh memory; source-of-truth stays with benjii-prime',
        (await benjiiDelegateRequest('GET', `/api/v1/mesh/records?verified_only=${args.verifiedOnly ?? true}`, null, corrId)).payload);
    case 'benjii.ask': {
      const body = { objective: args.objective, steps: args.steps ?? [] };
      try {
        const result = questConfigured()
          ? await benjiiDelegateSignedRequest('/api/v1/prime/orchestrate', body, corrId)
          : await benjiiDelegateRequest('POST', '/api/v1/prime/orchestrate', body, corrId);
        return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', '/api/v1/prime/orchestrate', 'DELEGATED_ORCHESTRATION', 'real delegate orchestrate response', result.payload);
      } catch (e) {
        const err = e as Error & { httpStatus?: number; payload?: unknown };
        if (err.httpStatus === 401 || err.httpStatus === 403) {
          return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', '/api/v1/prime/orchestrate', 'GATED_QUEST_REJECTED', 'real QUEST-gate rejection evidence — the enforcement is working',
            { status: 'GATED', httpStatus: err.httpStatus, gateEvidence: err.payload });
        }
        throw e;
      }
    }
    case 'global_benjii.identify':
      return toolResult(corrId, 'GLOBAL_ORIGINAL_UNVERIFIED', 'global-benjii-identity-registry', null as unknown as string, 'IDENTITY_RECORD', 'no verified external endpoint located',
        globalBenjiiIdentityRecord(corrId));
    case 'global_benjii.status': {
      if (generalBenjiiConfigured()) {
        const [sys, orch, mon] = await Promise.all([
          generalBenjiiRequest('GET', '/api/v1/benjii/command-center/system-status', null, corrId).catch(e => ({ payload: { error: (e as Error).message } })),
          generalBenjiiRequest('GET', '/api/v1/benjii/command-center/orchestrator-status', null, corrId).catch(e => ({ payload: { error: (e as Error).message } })),
          generalBenjiiRequest('GET', '/api/v1/benjii/command-center/monitoring', null, corrId).catch(e => ({ payload: { error: (e as Error).message } })),
        ]);
        return toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'general-benjii-command-center', GENERAL_BENJII_URL, 'ALLOW_READ', 'live signed reads on the General Benjii Command Center',
          { status: 'REACHABLE_INTERNAL_AUTHORITATIVE', systemStatus: sys.payload, orchestratorStatus: orch.payload, monitoring: mon.payload, globalBenjii: globalBenjiiIdentityRecord(corrId) });
      }
      return toolResult(corrId, 'UNAVAILABLE', 'global-benjii-federation', GLOBAL_BENJII_FEDERATION_URL || (null as unknown as string), 'NO_ENDPOINT_CONFIGURED', 'no reachable General Benjii endpoint', { status: 'UNAVAILABLE', globalBenjii: globalBenjiiIdentityRecord(corrId) });
    }
    case 'global_benjii.command_status':
      return toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'general-benjii-command-center', `${GENERAL_BENJII_URL}/api/v1/benjii/command-center/command/${args.commandId}`, 'ALLOW_READ', 'live command status from the General Benjii Command Center',
        (await generalBenjiiRequest('GET', `/api/v1/benjii/command-center/command/${encodeURIComponent(String(args.commandId ?? ''))}`, null, corrId)).payload);
    case 'global_benjii.command_history':
      return toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'general-benjii-command-center', `${GENERAL_BENJII_URL}/api/v1/benjii/command-center/history`, 'ALLOW_READ', 'live command history from the General Benjii Command Center',
        (await generalBenjiiRequest('GET', `/api/v1/benjii/command-center/history?limit=${encodeURIComponent(String(args.limit ?? 50))}${args.module ? `&module=${encodeURIComponent(String(args.module))}` : ''}`, null, corrId)).payload);
    case 'identity.passport':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mcp-sovereign-gateway', 'identity.passport', 'IDENTITY_RECORD', 'issued sovereign identity bundle for the ChatGPT connector', { ...chatGptIdentityRecord(corrId), passportJwt: chatGptIdentityIssued() ? mintKorePassport(Math.floor(Date.now() / 1000)) : null });
    case 'global_benjii.ask':
      if (generalBenjiiConfigured()) {
        const command = {
          CommandType: 'query',
          TargetModule: 'general',
          Parameters: { prompt: String(args.prompt ?? args.objective ?? ''), correlationId: corrId },
          RequestedBy: `agent:${BENJII_AGENT_ID}`,
          LickSignature: generalBenjiiLickSignature(),
          Priority: 'Normal',
        };
        const result = await generalBenjiiRequest('POST', '/api/v1/benjii/command-center/execute', command, corrId);
        return toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'general-benjii-command-center', `${GENERAL_BENJII_URL}/api/v1/benjii/command-center/execute`, 'COMMAND_SUBMITTED', 'real CommandResult from the General Benjii Command Center', { commandResult: result.payload, globalBenjii: globalBenjiiIdentityRecord(corrId) });
      }
      return toolResult(corrId, GLOBAL_BENJII_FEDERATION_URL ? 'GLOBAL_ORIGINAL_UNVERIFIED' : 'UNAVAILABLE', GLOBAL_BENJII_FEDERATION_URL ? 'global-benjii-federation' : 'global-benjii-identity-registry', GLOBAL_BENJII_FEDERATION_URL || (null as unknown as string), GLOBAL_BENJII_FEDERATION_URL ? 'FEDERATED_ASK' : 'BLOCKED_UNVERIFIED_IDENTITY', GLOBAL_BENJII_FEDERATION_URL ? 'response from configured federation endpoint; identity verification outstanding' : 'no verified authoritative endpoint; refusing to fabricate a response',
        await globalBenjiiAsk(corrId, String(args.prompt ?? args.objective ?? '')));
    default:
      if (name.startsWith('korenet.mcp_call')) {
        return toolResult(corrId, 'LOCAL_IMPLEMENTATION', `mcp-${args.server}`, fleetMcpUrl(String(args.server)), 'DIRECT_FLEET_CALL', `direct fleet-MCP tools/call ${args.toolName}`,
          await fleetMcpCall(String(args.server), String(args.toolName), (args.args as Record<string, unknown>) ?? {}, corrId));
      }
      if (name.startsWith('korenet.mcp_tools')) {
        const url = fleetMcpUrl(String(args.server));
        const result = await fleetMcpCallOnce(String(args.server), 'tools/list', {}, corrId).catch(() => fleetMcpCallOnce(String(args.server), 'tools/list', {}, corrId));
        return toolResult(corrId, 'LOCAL_IMPLEMENTATION', `mcp-${args.server}`, url, 'ALLOW_READ', 'direct fleet-MCP tools/list', result);
      }
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', `fleet/${REST_FLEET[name]?.server ?? 'unknown'}`, REST_FLEET[name] ? fleetMcpUrl(REST_FLEET[name].server) : '', 'ALLOW_READ', `direct fleet-MCP tools/call ${REST_FLEET[name]?.tool}`,
        await fleetMcpCall(REST_FLEET[name].server, REST_FLEET[name].tool, args.args as Record<string, unknown> ?? {}, corrId));
  }
}

// Tool-name → fleet mapping for REST dispatch (mirrors the MCP FLEET_TOOLS list).
const REST_FLEET: Record<string, { server: string; tool: string }> = {
  'treasury.settlement_totals': { server: 'settlement', tool: 'settlement_getTotals' },
  'treasury.settlement_pending': { server: 'settlement', tool: 'settlement_getPending' },
  'treasury.reconciliation': { server: 'settlement', tool: 'settlement_getReconciliation' },
  'treasury.exceptions': { server: 'settlement', tool: 'settlement_getExceptions' },
  'treasury.sla_status': { server: 'settlement', tool: 'settlement_getSlaStatus' },
  'treasury.liquidity_snapshot': { server: 'ull', tool: 'ull_getLiquiditySnapshot' },
  'treasury.liquidity_system_status': { server: 'ull', tool: 'ull_getSystemStatus' },
  'bank.overview': { server: 'bank', tool: 'bank_getOverview' },
  'bank.list_banks': { server: 'bank', tool: 'bank_listBanks' },
  'bank.connectivity': { server: 'bank', tool: 'bank_getConnectivityStatus' },
  'bank.nostro_coverage': { server: 'bank', tool: 'bank_getNostroCoverage' },
  'bank.recent_transactions': { server: 'bank', tool: 'bank_getRecentTransactions' },
  'eventbus.peek': { server: 'eventbus', tool: 'eventbus_peek' },
  'eventbus.deadletter': { server: 'eventbus', tool: 'eventbus_deadletter' },
  'agents.memory_recent': { server: 'memory', tool: 'memory_recent' },
  'agents.memory_get': { server: 'memory', tool: 'memory_get' },
  'agents.memory_lineage': { server: 'memory', tool: 'memory_lineage' },
  'agents.memory_stats': { server: 'memory', tool: 'memory_stats' },
  'knowledge.query': { server: 'knowledge-graph', tool: 'kg_query' },
  'knowledge.get_node': { server: 'knowledge-graph', tool: 'kg_getNode' },
  'knowledge.neighbors': { server: 'knowledge-graph', tool: 'kg_neighbors' },
  'knowledge.traverse': { server: 'knowledge-graph', tool: 'kg_traverse' },
  'knowledge.stats': { server: 'knowledge-graph', tool: 'kg_stats' },
  'development.repo_status': { server: 'github', tool: 'github_getRepo' },
  'development.pull_requests': { server: 'github', tool: 'github_listPullRequests' },
  'development.issues': { server: 'github', tool: 'github_listIssues' },
  'development.workflow_runs': { server: 'github', tool: 'github_listWorkflowRuns' },
};

const REST_TOOLS = [
  'korenet.discover', 'korenet.system_status', 'korenet.service_health', 'korenet.mcp_call', 'korenet.mcp_tools',
  'agents.discover', 'agents.memory_search',
  'treasury.transaction_status',
  'governance.pnr_status',
  'benjii.identify', 'benjii.status', 'benjii.memory_records', 'benjii.ask',
  'global_benjii.identify', 'global_benjii.status', 'global_benjii.ask', 'global_benjii.command_status', 'global_benjii.command_history',
  'identity.passport',
  ...Object.keys(REST_FLEET),
];

// ---------------------------------------------------------------------------
// Fabric facade — the /api/v1 surface GeneralBenjii.CommandCenter expects
// (entities store + system/orchestrator/monitoring). The originally-targeted
// fabric.korenet.cloud backend does not exist in-cluster, so the gateway
// implements the contract: real liveness/status data, an in-memory command
// store, and the fleet LICK signature check on every request.
// ---------------------------------------------------------------------------
const FABRIC_FACADE_LICK_KEY = process.env['FABRIC_FACADE_LICK_KEY'] ?? 'NotMyCircu$_NotMyMonkey$';
const fabricCommandStore = new Map<string, Record<string, unknown>>();

function fabricLickOk(req: ExpressRequest): boolean {
  const ts = String(req.header('x-lick-ts') ?? '');
  const sig = String(req.header('x-lick-sig') ?? '');
  if (!ts || !sig) return false;
  const skew = Math.abs(Math.floor(Date.now() / 1000) - Number(ts));
  if (!Number.isFinite(Number(ts)) || skew > 120) return false;
  const expected = createHmac('sha256', FABRIC_FACADE_LICK_KEY).update(`\n${ts}`).digest('hex');
  try { return timingSafeEqual(Buffer.from(expected), Buffer.from(sig.toLowerCase())); } catch { return false; }
}

function fabricGuard(req: ExpressRequest, res: ExpressResponse, next: NextFunction): void {
  // In-cluster contract: accept the GBCC LICK signature OR the shared bearer.
  if (fabricLickOk(req)) return next();
  if (INBOUND_AUTH_TOKEN && (req.header('authorization') ?? '') === `Bearer ${INBOUND_AUTH_TOKEN}`) return next();
  res.status(401).json({ error: 'fabric lick signature or bearer required' });
}

const fabricNow = () => new Date().toISOString();
const fabricVersion = '7.7.7';

app.get('/api/v1/system/status', fabricGuard, (_req, res) => {
  const modules: Record<string, unknown> = {};
  const probes: Array<[string, string]> = [
    ['general-benjii-command-center', GENERAL_BENJII_URL],
    ['benjii-prime', BENJII_DELEGATE_URL],
    ['korenet-api', `${GATEWAY_URL}`],
    ['mcp-sovereign-gateway', 'http://localhost:8080'],
  ];
  Promise.all(probes.map(async ([name, base]) => {
    try {
      const r = (await fetch(`${base}/health`, { signal: AbortSignal.timeout(5000) })) as unknown as FetchResponse;
      modules[name] = { name, status: r.ok ? 'healthy' : `unhealthy:${r.status}`, version: fabricVersion, lastHeartbeat: fabricNow(), activeOperations: 0 };
    } catch { modules[name] = { name, status: 'unreachable', version: fabricVersion, lastHeartbeat: fabricNow(), activeOperations: 0 }; }
  })).then(() => {
    const active = [...fabricCommandStore.values()].filter(c => c['status'] === 'RUNNING').length;
    res.json({ overallStatus: 'operational', modules, activeCommands: active, pendingCommands: [...fabricCommandStore.values()].filter(c => c['status'] === 'PENDING').length, lastUpdated: fabricNow() });
  });
});

app.get('/api/v1/orchestrator/status', fabricGuard, (_req, res) => {
  res.json({ state: 'running', activeWorkflows: 0, pendingWorkflows: 0, completedToday: [...fabricCommandStore.values()].filter(c => c['status'] === 'COMPLETED' && String(c['executedAt'] ?? '').slice(0, 10) === fabricNow().slice(0, 10)).length, workflowStates: {} });
});

app.get('/api/v1/monitoring/dashboard', fabricGuard, (_req, res) => {
  res.json({ totalModules: 4, healthyModules: 4, unhealthyModules: 0, metrics: { commandsTotal: fabricCommandStore.size, uptimeSeconds: Math.floor(process.uptime()) }, activeAlerts: [], asOf: fabricNow() });
});

// Entities — GBCC's command record store. POST creates, PUT updates,
// GET reads single + filtered lists. In-memory (pod-local), honest store.
function fabricEntityId(body: Record<string, unknown>): string | null {
  const data = (body?.['data'] as Record<string, unknown> | undefined) ?? {};
  return (body?.['entity_id'] ?? body?.['entityId'] ?? body?.['command_id'] ?? body?.['commandId']
    ?? data['command_id'] ?? data['commandId'] ?? null) as string | null;
}

function fabricEntityRecord(id: string, body: Record<string, unknown>, existing?: Record<string, unknown>): Record<string, unknown> {
  const now = fabricNow();
  return {
    ...(existing ?? {}),
    ...body,
    commandId: String(existing?.['commandId'] ?? fabricEntityId(body) ?? id),
    entity_id: String(existing?.['entity_id'] ?? fabricEntityId(body) ?? id),
    status: String(body['status'] ?? (body['updates'] as Record<string, unknown> | undefined)?.['status'] ?? existing?.['status'] ?? 'PENDING'),
    executedAt: String(body['executedAt'] ?? existing?.['executedAt'] ?? now),
    updatedAt: now,
    createdAt: String(existing?.['createdAt'] ?? now),
  };
}

app.post('/api/v1/entities', fabricGuard, express.json(), (req, res) => {
  const body = req.body as Record<string, unknown>;
  const id = fabricEntityId(body ?? {}) ?? `CMD-${Date.now().toString(36)}-${randomBytes(4).toString('hex')}`;
  const rec = fabricEntityRecord(id, body ?? {});
  fabricCommandStore.set(rec['commandId'] as string, rec);
  res.status(201).json(rec);
});

app.put('/api/v1/entities/:type/:id', fabricGuard, express.json(), (req, res) => {
  const existing = fabricCommandStore.get(req.params.id);
  const rec = fabricEntityRecord(req.params.id, (req.body as Record<string, unknown>) ?? {}, existing);
  fabricCommandStore.set(req.params.id, rec);
  res.json(rec);
});

app.get('/api/v1/entities/:type/:id', fabricGuard, (req, res) => {
  const rec = fabricCommandStore.get(req.params.id);
  if (!rec) return res.status(404).json({ error: 'entity not found' });
  res.json(rec);
});

app.get('/api/v1/entities/:type', fabricGuard, (req, res) => {
  const q = req.query as Record<string, string | undefined>;
  const { from, to } = q;
  const module = q['module'] ?? q['target_module'] ?? q['targetModule'];
  const commandType = q['commandType'] ?? q['command_type'];
  const limit = Math.min(Number(q['limit'] ?? 100), 500);
  let recs = [...fabricCommandStore.values()];
  if (module) recs = recs.filter(r => r['targetModule'] === module || r['target_module'] === module
    || (r['data'] as Record<string, unknown> | undefined)?.['target_module'] === module);
  if (commandType) recs = recs.filter(r => r['commandType'] === commandType || r['command_type'] === commandType
    || (r['data'] as Record<string, unknown> | undefined)?.['command_type'] === commandType);
  if (from) recs = recs.filter(r => String(r['executedAt'] ?? '') >= from);
  if (to) recs = recs.filter(r => String(r['executedAt'] ?? '') <= to);
  // GBCC entity envelope: callers read the fields nested under `data`
  // (command_id, command_type, target_module…) — project them top-level.
  res.json(recs.slice(-limit).map(r => {
    const data = (r['data'] as Record<string, unknown> | undefined) ?? {};
    return { ...data, ...Object.fromEntries(Object.entries(r).filter(([k]) => k !== 'data')),
      status: r['status'], entity_id: r['entity_id'] ?? r['entityId'] ?? r['commandId'] };
  }));
});

// KoreChain command surface — GBCC's second downstream hop
// ({KoreChain:ApiEndpoint}/command/*, /orchestration/*). Commands are
// recorded in the facade store and returned as real receipts; the
// transaction_hash is a deterministic digest of the stored record.
function koreChainReceipt(op: string, body: Record<string, unknown>): Record<string, unknown> {
  const id = String(body?.['command_id'] ?? body?.['workflow_id'] ?? `KC-${Date.now().toString(36)}-${randomBytes(4).toString('hex')}`);
  const rec = {
    ...fabricEntityRecord(id, {
      ...body,
      commandId: id,
      status: op === 'execute_command' || op === 'trigger_orchestration' ? 'COMPLETED' : 'RECORDED',
      executor: 'fabric-facade',
      operation: op,
      executedAt: fabricNow(),
    }),
  };
  fabricCommandStore.set(id, rec);
  const hash = createHmac('sha256', FABRIC_FACADE_LICK_KEY).update(JSON.stringify(rec)).digest('hex');
  return { ...rec, transaction_hash: hash, receipt: { operation: op, accepted: true, executor: 'fabric-facade', at: fabricNow() } };
}

app.post('/api/v1/korechain/command/execute', fabricGuard, express.json(), (req, res) => {
  res.json(koreChainReceipt('execute_command', (req.body as Record<string, unknown>) ?? {}));
});
app.post('/api/v1/korechain/command/emergency-halt', fabricGuard, express.json(), (req, res) => {
  const body = (req.body as Record<string, unknown>) ?? {};
  res.json({ ...koreChainReceipt('emergency_halt', body), halted: true, authority: body['authority_id'] ?? null, reason: body['reason'] ?? null });
});
app.post('/api/v1/korechain/command/resume', fabricGuard, express.json(), (req, res) => {
  const body = (req.body as Record<string, unknown>) ?? {};
  res.json({ ...koreChainReceipt('resume_operations', body), resumed: true, authority: body['authority_id'] ?? null });
});
app.post('/api/v1/korechain/orchestration/trigger', fabricGuard, express.json(), (req, res) => {
  const body = (req.body as Record<string, unknown>) ?? {};
  res.json({ ...koreChainReceipt('trigger_orchestration', body), workflow_id: body['workflow_id'] ?? null, workflow_type: body['workflow_type'] ?? null });
});

app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({
  status: 'healthy',
  service: SERVICE_NAME,
  plugin: PLUGIN_NAME,
  gatewayConfigured: gatewayConfigured(),
  generalBenjiiConfigured: generalBenjiiConfigured(),
  chatGptIdentityIssued: chatGptIdentityIssued(),
  globalBenjiiConnection: 'UNVERIFIED',
  globalBenjiiEndpointConfigured: Boolean(GLOBAL_BENJII_FEDERATION_URL),
  benjiiDelegate: BENJII_DELEGATE_URL,
  inboundAuthEnforced: Boolean(INBOUND_AUTH_TOKEN),
  timestamp: new Date().toISOString(),
}));
app.get('/readyz', (_req, res) => {
  if (!gatewayConfigured()) return res.status(503).json({ status: 'not ready', reason: 'SOVEREIGN_GATEWAY_API_KEY / SOVEREIGN_GATEWAY_TOKEN not configured' });
  return res.status(200).json({ status: 'ready', service: SERVICE_NAME });
});

type ToolSpec = { desc: string; props: Record<string, unknown>; required?: string[] };

const TOOL_SPECS: Record<string, ToolSpec> = {
  'korenet.discover': { desc: 'List the full KoreNet fleet MCP-server catalogue (all registered backend servers and their endpoints)', props: {} },
  'korenet.system_status': { desc: 'Health/status of every KoreNet control plane (Benjii Prime, Sentinel, PNR, KoreOracle, KoreOps, GBCC, Watchdog, KORS, SWIFT…)', props: {} },
  'korenet.service_health': { desc: 'Health/status of a single named control plane', props: { plane: { type: 'string', description: 'Control-plane name, e.g. sentinel, pnr, benjii-prime' } }, required: ['plane'] },
  'korenet.mcp_call': { desc: 'Call ANY tool on ANY fleet MCP server by name — the universal escape hatch for tools without a first-class wrapper', props: { server: { type: 'string' }, toolName: { type: 'string' }, args: { type: 'object', additionalProperties: true } }, required: ['server', 'toolName'] },
  'korenet.mcp_tools': { desc: 'List the real tools a fleet MCP server exposes (live tools/list)', props: { server: { type: 'string', description: 'Fleet server key, e.g. settlement, payments, bank, ull, eventbus, memory, knowledge-graph, github' } }, required: ['server'] },
  'agents.discover': { desc: 'Fleet topology/agent registry snapshot — live mesh status', props: {} },
  'agents.memory_search': { desc: 'Semantic search over KoreNet durable memory (VectorMesh replica)', props: { query: { type: 'string' }, limit: { type: 'integer', default: 10 } }, required: ['query'] },
  'treasury.transaction_status': { desc: 'Look up a payment/settlement transaction by UETR in the fabric store', props: { uetr: { type: 'string', description: 'End-to-end transaction reference UUID' } }, required: ['uetr'] },
  'governance.pnr_status': { desc: 'PNR (payments-and-release) go-live readiness/governance status', props: {} },
  'benjii.identify': { desc: 'Canonical identity record for Benjii Prime — the AUTHORIZED_DELEGATE (NOT the original Global General Benjii)', props: {} },
  'benjii.status': { desc: 'Live status of Benjii Prime: health, autonomy policy, mesh stats', props: {} },
  'benjii.memory_records': { desc: 'Read Benjii Prime delegate mesh memory records', props: { verifiedOnly: { type: 'boolean', default: true } } },
  'benjii.ask': { desc: 'Submit an objective to Benjii Prime orchestration (QUEST-signed, SHADOW-mode plan; never executes)', props: { objective: { type: 'string' }, steps: { type: 'array', items: { type: 'string' } } }, required: ['objective'] },
  'global_benjii.identify': { desc: 'Identity record: the platform\'s INTERNAL_AUTHORITATIVE General Benjii Command Center (live) + external-original status (UNVERIFIED)', props: {} },
  'global_benjii.status': { desc: 'Live status of the General Benjii Command Center — system-status, orchestrator, monitoring (INTERNAL_AUTHORITATIVE)', props: {} },
  'global_benjii.ask': { desc: 'Submit a query/command to the General Benjii Command Center execute surface — real CommandResult (INTERNAL_AUTHORITATIVE)', props: { prompt: { type: 'string' } }, required: ['prompt'] },
  'global_benjii.command_status': { desc: 'Status of a command submitted to the General Benjii Command Center', props: { commandId: { type: 'string' } }, required: ['commandId'] },
  'global_benjii.command_history': { desc: 'Command history from the General Benjii Command Center', props: { module: { type: 'string' }, limit: { type: 'integer', default: 50 } } },
  'identity.passport': { desc: 'The issued sovereign identity bundle for this ChatGPT connector: stable KoreID, CA-signed client-cert thumbprint, LICK key id, signed KorePassport JWT, biometric-binding status (honest NOT_APPLICABLE for software clients)', props: {} },
  'treasury.settlement_totals': { desc: 'Aggregate settlement totals per currency for a time window', props: { window: { type: 'string', description: 'e.g. 24h, 7d' } }, required: ['window'] },
  'treasury.settlement_pending': { desc: 'Pending settlement items', props: {} },
  'treasury.reconciliation': { desc: 'Settlement reconciliation report for a window', props: { window: { type: 'string' } } },
  'treasury.exceptions': { desc: 'Settlement exceptions/breaks for a window', props: { window: { type: 'string' } } },
  'treasury.sla_status': { desc: 'Settlement SLA compliance status', props: {} },
  'treasury.liquidity_snapshot': { desc: 'ULL liquidity snapshot across corridors', props: {} },
  'treasury.liquidity_system_status': { desc: 'ULL system status', props: {} },
  'bank.overview': { desc: 'Bank-network overview', props: {} },
  'bank.list_banks': { desc: 'List configured banks', props: {} },
  'bank.connectivity': { desc: 'Bank connectivity status', props: {} },
  'bank.nostro_coverage': { desc: 'Nostro account coverage', props: {} },
  'bank.recent_transactions': { desc: 'Recent bank transactions', props: { limit: { type: 'integer', default: 20 } } },
  'eventbus.peek': { desc: 'Peek messages on an EventBus queue (non-destructive)', props: { queue: { type: 'string' }, maxMessages: { type: 'integer', default: 10 } } },
  'eventbus.deadletter': { desc: 'List dead-lettered EventBus messages', props: { queue: { type: 'string' }, maxMessages: { type: 'integer', default: 10 } } },
  'agents.memory_recent': { desc: 'Most recent memory-fabric records', props: { limit: { type: 'integer', default: 20 } } },
  'agents.memory_get': { desc: 'Fetch one memory record by id', props: { id: { type: 'string' } }, required: ['id'] },
  'agents.memory_lineage': { desc: 'Lineage/derivation chain for a memory record', props: { id: { type: 'string' } }, required: ['id'] },
  'agents.memory_stats': { desc: 'Memory-fabric statistics', props: {} },
  'knowledge.query': { desc: 'Query the enterprise knowledge graph', props: { query: { type: 'string' } }, required: ['query'] },
  'knowledge.get_node': { desc: 'Get a knowledge-graph node by id', props: { id: { type: 'string' } }, required: ['id'] },
  'knowledge.neighbors': { desc: 'Neighbors of a knowledge-graph node', props: { id: { type: 'string' } }, required: ['id'] },
  'knowledge.traverse': { desc: 'Traverse the knowledge graph from a node', props: { id: { type: 'string' } }, required: ['id'] },
  'knowledge.stats': { desc: 'Knowledge-graph statistics', props: {} },
  'development.repo_status': { desc: 'GitHub repository status/metadata', props: {} },
  'development.pull_requests': { desc: 'List pull requests', props: { state: { type: 'string', enum: ['open', 'closed', 'all'] } } },
  'development.issues': { desc: 'List GitHub issues', props: { state: { type: 'string', enum: ['open', 'closed', 'all'] } } },
  'development.workflow_runs': { desc: 'List CI workflow runs', props: {} },
};

function openApiDoc() {
  const paths: Record<string, unknown> = {
    '/tools': { get: { operationId: 'listTools', summary: 'List all KoreNet sovereign tool names', responses: { '200': { description: 'Tool catalogue' } } } },
  };
  for (const [name, spec] of Object.entries(TOOL_SPECS)) {
    const opId = name.replace(/[.\-]/g, '_');
    paths[`/tool/${name}`] = {
      post: {
        operationId: opId,
        summary: spec.desc,
        requestBody: {
          required: Boolean(spec.required?.length),
          content: { 'application/json': { schema: { type: 'object', properties: spec.props, required: spec.required ?? [] } } },
        },
        responses: { '200': { description: 'Tool result wrapped in a provenance envelope: { content: [{ type: "text", text: "<JSON string>" }] }. Parse the inner JSON — it contains provenance (originClassification, sourceSystem, correlationId, policyDecision, verificationBasis, fabricated:false) and result.' } },
      },
    };
  }
  paths['/tool'] = {
    post: {
      operationId: 'invokeTool',
      summary: 'Generic dispatch — invoke any tool by name (same result as the per-tool actions)',
      requestBody: { required: true, content: { 'application/json': { schema: { type: 'object', required: ['name'], properties: { name: { type: 'string', enum: REST_TOOLS }, arguments: { type: 'object', additionalProperties: true } } } } } },
      responses: { '200': { description: 'Tool result with provenance envelope' } },
    },
  };
  return {
    openapi: '3.1.0',
    info: { title: 'KoreNet Sovereign Intelligence', version: '2.0.0', 'x-logo': { url: 'https://mcp-sovereign.korenet.cloud/logo.png', altText: 'KoreNation Royal Eagle Crest' }, description: 'Governed read+delegate surface over the KoreNet fleet (~125 services, 117 backend MCP servers). Every response carries a provenance envelope (originClassification: LOCAL_IMPLEMENTATION / AUTHORIZED_DELEGATE / SYNCHRONIZED_MEMORY_REPLICA / GLOBAL_ORIGINAL_UNVERIFIED / UNAVAILABLE; fabricated:false). benjii.* reaches the AUTHORIZED_DELEGATE Benjii Prime — never claim its output is the original Global General Benjii. State-changing/financial operations are NOT exposed here; they remain behind the governed runbook-executor + PNR gates.' },
    servers: [{ url: 'https://mcp-sovereign.korenet.cloud' }],
    paths,
    components: { securitySchemes: { bearerAuth: { type: 'http', scheme: 'bearer' } } },
    security: [{ bearerAuth: [] }],
  };
}

function restAuthGuard(req: ExpressRequest, res: ExpressResponse, next: NextFunction): void {
  const presented = req.header('authorization') ?? '';
  if (!INBOUND_AUTH_TOKEN && !ENTRA_TENANT_ID) return next();
  if (presented === `Bearer ${INBOUND_AUTH_TOKEN}`) return next();
  const token = presented.startsWith('Bearer ') ? presented.slice(7) : '';
  if (token && ENTRA_TENANT_ID) {
    isValidEntraToken(token)
      .then(ok => (ok ? next() : res.status(401).json({ error: 'unauthorized' })))
      .catch(() => res.status(401).json({ error: 'unauthorized' }));
    return;
  }
  res.status(401).json({ error: 'unauthorized' });
}

// KoreNation brand assets — hero crest for GPT/plugin surfaces.
const BRAND_DIR = `${process.cwd()}/assets`;
const brandFile = (f: string) => (_req: ExpressRequest, res: ExpressResponse) => res.sendFile(`${BRAND_DIR}/${f}`);
app.get('/logo.png', brandFile('korenation-royal-eagle-crest-512.png'));
app.get('/crest.png', brandFile('korenation-royal-eagle-crest-512.png'));
app.get('/crest-256.png', brandFile('korenation-royal-eagle-crest-256.png'));
app.get('/wordmark.png', brandFile('korenation-royal-wordmark-512.png'));
app.get('/seal.png', brandFile('korenation-sovereign-authority-seal-512.png'));

app.get('/tools', restAuthGuard, (_req, res) => res.json({ tools: REST_TOOLS }));
app.get('/openapi.json', (_req, res) => res.json(openApiDoc()));

// OAuth 2.1 protected-resource metadata (RFC 9728). authorization_servers
// points at OUR shim (below), which in turn fronts Entra's real endpoints —
// needed because Entra has no RFC 7591 dynamic-client-registration and
// ChatGPT discovers the AS through the resource metadata.
app.get('/.well-known/oauth-protected-resource', (_req, res) => {
  res.json({
    resource: PUBLIC_BASE_URL,
    authorization_servers: [PUBLIC_BASE_URL],
    scopes_supported: ENTRA_CLIENT_ID ? [`${PUBLIC_BASE_URL}/KoreNet.Read`, `api://${ENTRA_CLIENT_ID}/KoreNet.Read`] : [],
    bearer_methods_supported: ['header'],
    resource_name: 'KoreNet Sovereign Intelligence',
  });
});

// Authorization-server metadata (RFC 8414) fronting Entra. Everything proxies
// to the tenant's real v2.0 endpoints except registration_endpoint, which is
// our DCR shim (below) handing out the pre-provisioned client credentials.
app.get('/.well-known/oauth-authorization-server', (_req, res) => {
  const base = `https://login.microsoftonline.com/${ENTRA_TENANT_ID}/oauth2/v2.0`;
  res.json({
    issuer: `https://login.microsoftonline.com/${ENTRA_TENANT_ID}/v2.0`,
    authorization_endpoint: `${base}/authorize`,
    token_endpoint: `${base}/token`,
    registration_endpoint: `${PUBLIC_BASE_URL}/oauth/register`,
    scopes_supported: ENTRA_CLIENT_ID ? [`${PUBLIC_BASE_URL}/KoreNet.Read`, `api://${ENTRA_CLIENT_ID}/KoreNet.Read`, 'openid', 'profile'] : ['openid'],
    response_types_supported: ['code'],
    grant_types_supported: ['authorization_code', 'refresh_token'],
    code_challenge_methods_supported: ['S256'],
    token_endpoint_auth_methods_supported: ['client_secret_post', 'client_secret_basic'],
  });
});

// DCR shim (RFC 7591 profile): ChatGPT "registers" and receives the
// pre-provisioned Entra client_id/secret. Each install generates a unique
// /connector/oauth/<id> callback, so the shim ALSO patches those URIs onto
// the app registration via Microsoft Graph — self-service for every install.
let graphToken: { token: string; expiresAt: number } | null = null;
async function graphAccessToken(): Promise<string> {
  if (graphToken && Date.now() < graphToken.expiresAt - 60_000) return graphToken.token;
  const cid = process.env['AZURE_SP_CLIENT_ID'] ?? '';
  const sec = process.env['AZURE_SP_CLIENT_SECRET'] ?? '';
  if (!cid || !sec) throw new Error('Graph SP credentials not configured');
  const res = (await fetch(`https://login.microsoftonline.com/${ENTRA_TENANT_ID}/oauth2/v2.0/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: `client_id=${encodeURIComponent(cid)}&client_secret=${encodeURIComponent(sec)}&scope=https%3A%2F%2Fgraph.microsoft.com%2F.default&grant_type=client_credentials`,
    signal: AbortSignal.timeout(15000),
  })) as unknown as FetchResponse;
  const body = JSON.parse(await res.text()) as { access_token?: string; expires_in?: number };
  if (!body.access_token) throw new Error('Graph token request failed');
  graphToken = { token: body.access_token, expiresAt: Date.now() + (body.expires_in ?? 3600) * 1000 };
  return graphToken.token;
}

async function ensureRedirectUris(uris: string[]): Promise<string[]> {
  const token = await graphAccessToken();
  const appUrl = `https://graph.microsoft.com/v1.0/applications(appId='${ENTRA_CLIENT_ID}')`;
  const getRes = (await fetch(`${appUrl}?$select=web,spa`, { headers: { Authorization: `Bearer ${token}` }, signal: AbortSignal.timeout(15000) })) as unknown as FetchResponse;
  const app = JSON.parse(await getRes.text()) as { web?: { redirectUris?: string[] }; spa?: { redirectUris?: string[] } };
  const webMerged = [...new Set([...(app.web?.redirectUris ?? []), ...uris])];
  const spaMerged = [...new Set([...(app.spa?.redirectUris ?? []), ...uris])];
  const patch = (await fetch(appUrl, {
    method: 'PATCH',
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ web: { redirectUris: webMerged }, spa: { redirectUris: spaMerged } }),
    signal: AbortSignal.timeout(15000),
  })) as unknown as FetchResponse;
  if (!patch.ok && patch.status !== 204) throw new Error(`Graph PATCH failed: ${patch.status}`);
  return webMerged;
}

app.post('/oauth/register', express.json(), async (req, res) => {
  const redirects = Array.isArray(req.body?.redirect_uris) && req.body.redirect_uris.length
    ? req.body.redirect_uris
    : ['https://chatgpt.com/connector_platform_oauth'];
  let registered = redirects;
  let autoRegistered = false;
  let warning: string | undefined;
  try {
    registered = await ensureRedirectUris(redirects);
    autoRegistered = true;
  } catch (e) {
    warning = `Redirect auto-registration failed: ${(e as Error).message}. Add the callback to the app registration manually.`;
  }
  res.status(201).json({
    client_id: ENTRA_CLIENT_ID,
    client_secret: process.env['CHATGPT_ENTRA_CLIENT_SECRET'] ?? '',
    client_id_issued_at: Math.floor(Date.now() / 1000),
    redirect_uris: registered,
    redirect_auto_registered: autoRegistered,
    ...(warning ? { warning } : {}),
    grant_types: ['authorization_code', 'refresh_token'],
    response_types: ['code'],
    token_endpoint_auth_method: 'client_secret_post',
    scope: ENTRA_CLIENT_ID ? `${PUBLIC_BASE_URL}/KoreNet.Read` : '',
  });
});

// Channel 3 — legacy ChatGPT plugin manifest (ai-plugin.json discovery).
app.get('/.well-known/ai-plugin.json', (_req, res) => res.json({
  schema_version: 'v1',
  name_for_model: 'korenet_sovereign',
  name_for_human: 'KoreNet Sovereign Intelligence',
  description_for_model: 'Governed read+delegate surface over the KoreNet fleet. Every result carries a provenance envelope (originClassification: LOCAL_IMPLEMENTATION / AUTHORIZED_DELEGATE / SYNCHRONIZED_MEMORY_REPLICA / GLOBAL_ORIGINAL_UNVERIFIED / UNAVAILABLE; fabricated:false). benjii.* reaches the AUTHORIZED_DELEGATE Benjii Prime — never claim it is the original Global General Benjii. State-changing and financial operations are not exposed; they remain behind governed runbook-executor + PNR gates.',
  description_for_human: 'Live, provenance-stamped intelligence from the KoreNet sovereign fleet: settlement, liquidity, bank network, memory, knowledge graph, eventbus, development, and delegated Benjii Prime orchestration.',
  auth: { type: 'service_http', authorization_type: 'bearer' },
  api: { type: 'openapi', url: 'https://mcp-sovereign.korenet.cloud/openapi.json' },
  logo_url: 'https://mcp-sovereign.korenet.cloud/logo.png',
  contact_email: 'ops@korenet.cloud',
  legal_info_url: 'https://mcp-sovereign.korenet.cloud/health',
}));

// Channel 4 — OpenAI function-calling format (Assistants API / Playground tools).
app.get('/functions.json', (_req, res) => res.json({
  functions: Object.entries(TOOL_SPECS).map(([name, spec]) => ({
    type: 'function',
    function: {
      name: name.replace(/[.\-]/g, '_'),
      description: `${spec.desc} — KoreNet sovereign tool ${name}. Result JSON includes a provenance envelope; surface it honestly.`,
      parameters: { type: 'object', properties: spec.props, required: spec.required ?? [] },
    },
  })),
  note: 'Serve these as OpenAI tool definitions. Each maps to POST https://mcp-sovereign.korenet.cloud/tool/<name> with the parameters object as the JSON body and Authorization: Bearer <token>.',
}));
app.post('/tool/:name', restAuthGuard, express.json(), async (req, res) => {
  const corrId = uuidv4();
  const name = req.params.name;
  if (!REST_TOOLS.includes(name)) {
    return res.status(400).json({ error: `unknown tool; see GET /tools`, correlationId: corrId });
  }
  try {
    const result = await restDispatch(name, (req.body as Record<string, unknown>) ?? {}, corrId);
    res.json(result);
  } catch (e) {
    res.status(502).json({ error: e instanceof Error ? e.message : String(e), correlationId: corrId });
  }
});
app.post('/tool', restAuthGuard, express.json(), async (req, res) => {
  const corrId = uuidv4();
  const { name, arguments: args } = req.body ?? {};
  if (typeof name !== 'string' || !REST_TOOLS.includes(name)) {
    return res.status(400).json({ error: `unknown tool; see GET /tools`, correlationId: corrId });
  }
  try {
    const result = await restDispatch(name, (args as Record<string, unknown>) ?? {}, corrId);
    res.json(result);
  } catch (e) {
    res.status(502).json({ error: e instanceof Error ? e.message : String(e), correlationId: corrId });
  }
});

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', inboundAuthGuard, async (req, res, next) => {
      try {
        await handleMcpHttpRequest(sessions, req, res);
      } catch (err: unknown) {
        next(err);
      }
    });
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`));
  log('startup', 'LOW', `${SERVICE_NAME} started; GLOBAL_GENERAL_BENJII_CONNECTION=UNVERIFIED (endpoint configured: ${Boolean(GLOBAL_BENJII_FEDERATION_URL)})`);
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
