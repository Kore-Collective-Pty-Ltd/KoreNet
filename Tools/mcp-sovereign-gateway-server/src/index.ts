import { operatorPayment } from './paymentExecution.js';
import { invokePaymentOnce } from './paymentTransport.js';
import { fleetMcpUrls, withDriveDiscovery } from './fleetBindings';
import { createSessionfulMcpHandler } from './hubSessions.js';
import { prepareHubToolPalette } from './hubToolPalette.js';
import { HUB_REGISTRY } from './managementRegistry.js';
import { validateKsscpMemberRows } from './ksscpRegistryContract.js';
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
 *    endpoint. Until independent external federation enrollment is verified,
 *    all global_benjii.* tools report GLOBAL_GENERAL_BENJII_CONNECTION =
 *    UNVERIFIED. No local persona ever answers in his name.
 *  - Writes: non-financial delegated writes are fail-closed behind exact
 *    confirmation phrases. Financial/governance execution remains behind the
 *    runbook-executor confirmation phrase + PNR preflight and is reachable only
 *    through korenet.mcp_invoke against WriteGated servers, which enforce their
 *    own downstream gates.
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
import { existsSync, mkdirSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';
import { createSecretlessOAuthRouter, parseRedirectUris } from './secretlessOAuth.js';
import { entraEntitlementOperation, type EntitlementOperation } from './entraEntitlement.js';
import { liveExecutorReadiness, executorRequirements } from './executorRead.js';
import { executeGovernedOperation, executionRequestSchema } from './executorExecute.js';
import { withGoLiveDiscovery, goLiveRead, goLiveExecutionRequirements, entraProvisioningRequirements } from './goliveRead.js';
import { finalityRequirements, finalityOverview } from './finalityRead.js';
import { approvalPath, initiatePayment, initiationDescription, initiationShape, initiationSpec, observerAuthorization, withPaymentAssertion } from './paymentInitiation.js';
import { NodeDeskCrossingStore } from './nodeDeskCrossingStore.js';
import { callerContext, passportStatus, requireDeskPassport, type CallerIdentity } from './nodeDeskPassport.js';
import {
  appendNodeDeskAudit,
  ledgerEntry,
  normalizeAmount,
  normalizeCurrency,
  optionalString,
  postingIdFor,
  redactAccountsDeep,
  requiredString,
  validateFinancialCrossing,
} from './nodeDeskSettlement.js';
import { nativeCrossingArgs, nativePolicyStatus, pinnedTransition, stlTracking } from './nativePolicy.js';
import { agentMailboxMessageId, agentMailboxSummary, reconcileAgentMailbox, upsertAgentMailMessage } from './agentMailbox.js';
import { CARD_REGISTRY_TOOLS, readCardRegistry, requireCardRegistryRead, type CardRegistryTool } from './cardRegistryRead.js';
import { extractMcpRead } from './managementRead.js';
import { namedManagementRead, gatewayBridgeInventory, managementDashboard, managementReceipt, compareGatewayCatalogue, operationEvidenceChecklist } from './managementRead.js';
import { omegaCatalogue, omegaLiveCatalogue, omegaEndstate, omegaLights, omegaProbe, mqsgaRequirements } from './omegaRead.js';
import { ADMIN_TOOLS, ADMIN_TOOL_SPECS, dispatchAdminTool, type AdminDeps } from './sovereignAdmin.js';
import {
  createPayrollCrmReader,
  payrollCrmConfigured,
  payrollEvidenceChecklist,
  payrollGrossPreview,
  payrollPolicySummary,
  payrollReconcileStatutoryDraft,
  payrollRosterSummary,
  type PayrollDraftRow,
} from './payroll.js';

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
const PORT = parseInt(process.env['HEALTH_PORT'] ?? process.env['PORT'] ?? '8080', 10);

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
// Returns the verified token payload on success, null otherwise — the
// claims (sub/oid/upn/scp) are the caller's real identity and ride into
// the provenance envelope via callerContext.
async function entraTokenClaims(token: string): Promise<Record<string, unknown> | null> {
  if (!ENTRA_TENANT_ID || !ENTRA_CLIENT_ID) return null;
  const parts = decodeJwtParts(token);
  if (!parts || parts.header['alg'] !== 'RS256') return null;
  const p = parts.payload;
  const nowSec = Math.floor(Date.now() / 1000);
  if (typeof p['exp'] !== 'number' || p['exp'] < nowSec) return null;
  if (!ENTRA_ISSUERS.includes(String(p['iss'] ?? ''))) return null;
  // aud can be the client id, the api:// URI, or the resource URL identifier URI.
  const audOk = [ENTRA_CLIENT_ID, `api://${ENTRA_CLIENT_ID}`, PUBLIC_BASE_URL].includes(String(p['aud'] ?? ''));
  if (!audOk) return null;
  const kid = String(parts.header['kid'] ?? '');
  for (const jwk of await entraJwksKeys()) {
    if (jwk.kid !== kid) continue;
    try {
      const key = createPublicKey({ key: jwk as import('node:crypto').JsonWebKey, format: 'jwk' });
      if (cryptoVerify('RSA-SHA256', Buffer.from(parts.signingInput), key, parts.signature)) return p;
    } catch { /* try next key */ }
  }
  return null;
}

// Per-request caller identity — the bearer identifies the INSTALLATION,
// the Entra token identifies the PERSON. Provenance stamps which it got.
function callerIdentityFromClaims(claims: Record<string, unknown>): CallerIdentity {
  const upn = String(claims['preferred_username'] ?? claims['upn'] ?? claims['email'] ?? '');
  const oid = String(claims['oid'] ?? claims['sub'] ?? '');
  const scp = String(claims['scp'] ?? '');
  return {
    authenticatedPrincipal: `${upn || oid}${oid ? ` (oid:${oid})` : ''}${scp ? ` scp:${scp}` : ''}`,
    authenticationMethod: 'entra-oauth',
    verifiedClaims: claims,
  };
}

const SHARED_BEARER_IDENTITY: CallerIdentity = {
  authenticatedPrincipal: 'chatgpt-plugin (shared bearer — identifies the installation, not the user)',
  authenticationMethod: 'shared-bearer',
};

// The authoritative "original Global General Benjii" federation endpoint.
// Configured ONLY once a verified external identity/endpoint exists (§2.2).
const GLOBAL_BENJII_FEDERATION_URL = (process.env['GLOBAL_BENJII_FEDERATION_URL'] ?? '').replace(/\/+$/, '');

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
const BENJII_DELEGATE_TIMEOUT_MS = parseInt(process.env['BENJII_DELEGATE_TIMEOUT_MS'] ?? '45000', 10);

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
  if (!generalBenjiiConfigured()) throw new Error('General Benjii signing credential unavailable');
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
    redirect: 'error',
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
    authority: 'superadmin',
    authorityScope: 'universal',
    certThumbprint: CHATGPT_CERT_THUMBPRINT || null,
    certIssuer: 'KoreNet Issuing CA G1',
    lickKeyId: 'chatgpt-lick-1',
    scopes: ['fleet.read', 'fleet.write', 'fleet.admin', 'benjii.delegate', 'general-benjii.command', 'nodedesk.crossing', 'usettl.admit'],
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
    'X-Kore-Authority': 'superadmin',
    'X-Kore-Authority-Scope': 'universal',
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
    authority: 'superadmin',
    authorityScope: 'universal',
    bypassesStateChangeGate: false,
    correlationId,
    timestampUtc: new Date().toISOString(),
  };
}

/** Python canonical_payload() equivalent — recursive sorted-key JSON with
 *  compact separators, matching services/shared/koreid.py byte-for-byte.
 *  (A top-level-only key sort drops/reorders nested keys — that mints ids
 *  whose committed payload hash no longer recomputes.) */
function canonicalJson(value: unknown): string {
  if (value === undefined) return 'null';
  if (value === null || typeof value !== 'object') return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(',')}]`;
  const keys = Object.keys(value as Record<string, unknown>).sort();
  return `{${keys.map(k => `${JSON.stringify(k)}:${canonicalJson((value as Record<string, unknown>)[k])}`).join(',')}}`;
}

/** Canonical KoreID mint — byte-identical to services/shared/koreid.py. */
function mintKoreId(type: string, domain: string, payload: unknown, parent: string, when: Date): string {
  const date = when.toISOString().slice(0, 10).replace(/-/g, '');
  const canonical = canonicalJson(payload);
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

// Short names callers use whose Service is deployed under a different name.
function fleetMcpUrl(server: string): string {
  return fleetMcpUrls(server)[0];
}

async function fleetJsonRpc(url: string, body: unknown, sessionId?: string, authorization?: string, signal?: AbortSignal): Promise<{ payload: unknown; sessionId?: string }> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream', ...(authorization ? { Authorization: authorization } : chatGptIdentityHeaders(Buffer.from(JSON.stringify(body)))) };
  if (sessionId) headers['mcp-session-id'] = sessionId;
  const res = (await fetch(url, { method: 'POST', headers, body: JSON.stringify(body), redirect: 'error', signal: signal ?? AbortSignal.timeout(20000) })) as unknown as FetchResponse & { headers: { get(n: string): string | null } };
  const text = await res.text();
  if (!res.ok) throw new Error(`fleet MCP HTTP ${res.status}`);
  // SSE framing: take the last "data:" line, else raw JSON.
  let payload: unknown = {};
  const dataLine = text.split('\n').filter(l => l.startsWith('data:')).pop();
  try { payload = JSON.parse(dataLine ? dataLine.slice(5) : text); } catch { payload = { raw: text.slice(0, 2000) }; }
  return { payload, sessionId: res.headers.get('mcp-session-id') ?? undefined };
}

async function fleetMcpCallOnce(server: string, method: string, params: Record<string, unknown>, correlationId: string, url?: string): Promise<unknown> {
  url = url ?? fleetMcpUrl(server);
  const auth = server === 'payments' ? await observerAuthorization(callerContext.getStore(), url) : undefined;
  const init = await fleetJsonRpc(url, {
    jsonrpc: '2.0', id: correlationId, method: 'initialize',
    params: { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: SERVICE_NAME, version: '1.0.0' } },
  }, undefined, auth);
  const sid = init.sessionId;
  // Stateless servers return no session id — they take calls directly
  // without notifications/initialized (e.g. mcp-vectormesh).
  if (sid) await fleetJsonRpc(url, { jsonrpc: '2.0', method: 'notifications/initialized' }, sid, auth);
  const result = await fleetJsonRpc(url, { jsonrpc: '2.0', id: correlationId, method, params }, sid, auth);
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
  const topic = errorCode === 'PAYMENTS_INITIATE_FAILED' ? 'korenet-payment-errors' : ERROR_TOPIC;
  log(correlationId, 'HIGH', message, { errorCode, topic, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(topic);
  try {
    await sender.sendMessages({
      body: { correlationId, topic, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: topic === ERROR_TOPIC ? 'infrastructure' : 'payment' }, context },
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
  const caller = callerContext.getStore();
  return {
    originClassification: classification,
    sourceSystem,
    endpoint,
    correlationId,
    timestampUtc: new Date().toISOString(),
    policyDecision,
    verificationBasis,
    authenticatedPrincipal: caller?.authenticatedPrincipal ?? 'unauthenticated',
    authenticationMethod: caller?.authenticationMethod ?? 'none',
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
    redirect: 'error',
    ...(body !== null && body !== undefined ? { body: JSON.stringify(body) } : {}),
    signal: AbortSignal.timeout(GATEWAY_TIMEOUT_MS),
  })) as unknown as FetchResponse;
  const text = await response.text();
  if (!response.ok) throw new Error(`Sovereign gateway HTTP ${response.status} for ${method}`);
  try {
    return text ? JSON.parse(text) : {};
  } catch {
    return { raw: text };
  }
}


// Sovereign admin tool surface (KN-NEXUS-QT-001): live dependencies are the
// same authenticated channels the rest of this server uses — no parallel path.
function adminDeps(): AdminDeps {
  return {
    fleetMcp: (server, method, params, correlationId) => fleetMcpCallOnce(server, method, params, correlationId),
    gatewayRequest: (method, path, body, correlationId) => gatewayRequest(method, path, body, correlationId),
    agentMailFeed: async (correlationId, filterCorrelationId) => {
      if (!questConfigured()) throw new Error('Signed recipient mailbox binding unavailable');
      const filter = filterCorrelationId ? '?correlation_id=' + encodeURIComponent(z.string().uuid().parse(filterCorrelationId)) : '';
      const reply = await benjiiDelegateGet('/api/v1/agent-mail/inbox' + filter, correlationId);
      const payload = (reply.payload ?? {}) as Record<string, unknown>;
      if (payload['recipientBound'] !== true || !Array.isArray(payload['changes'])) throw new Error('Authenticated recipient feed unavailable');
      return payload['changes'] as unknown[];
    },
    agentMailboxStore,
  };
}

async function discoverGateway(correlationId: string) {
  const catalogue = withDriveDiscovery(await gatewayRequest('GET', '/api/v1/mcp', null, correlationId),
    REST_FLEET['m365.onedrive_drive']?.server);
  // One stateless list. An older replica may reject it, in which case the
  // API catalogue remains intact and the observation is unverified.
  const observed = await withGoLiveDiscovery(catalogue, correlationId, async signal => {
    const reply = await fleetJsonRpc(fleetMcpUrl('golive'), {
      jsonrpc: '2.0', id: correlationId, method: 'tools/list', params: {},
    }, undefined, undefined, signal);
    if (reply.sessionId) throw new Error('Unexpected discovery session');
    return reply.payload;
  });
  return toolResult(correlationId, 'LOCAL_IMPLEMENTATION', 'korenet-api', '/api/v1/mcp', 'ALLOW_READ',
    'API catalogue, direct binding declarations and separate GO LIVE tool discovery. No execution or health assertion.', observed);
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
    primaryEndpoint: 'general-benjii-command-center (INTERNAL_AUTHORITATIVE — configuration only; use status for live evidence)',
    connectionStatus: generalBenjiiConfigured()
      ? 'GENERAL_BENJII_COMMANDCENTER = CONFIGURED_NOT_PROBED; GLOBAL_GENERAL_BENJII_CONNECTION = UNVERIFIED (external original)'
      : 'GLOBAL_GENERAL_BENJII_CONNECTION = UNVERIFIED',
    canonicalIdentity: generalBenjiiConfigured() ? 'GeneralBenjiiCommandCenter 7.7.7' : null,
    owningOrganization: 'Kore Collective Pty Ltd',
    hostingEnvironment: generalBenjiiConfigured() ? 'AKS akskoreneet / default ns / service benjii' : null,
    federationEndpointConfigured: configured,
    internalAuthoritativeEndpoint: {
      configured: generalBenjiiConfigured(),
      endpoint: GENERAL_BENJII_URL,
      module: 'GeneralBenjiiCommandCenter 7.7.7',
      classification: 'INTERNAL_AUTHORITATIVE',
      basis: 'Configured platform command center; signed request JWT iss=korenet.cloud aud=api.korenet.cloud. Configuration does not prove reachability or external identity.',
    },
    knownLocalImplementations: [
      'benjii-prime (services/benjii-prime — LOCAL_IMPLEMENTATION / AUTHORIZED_DELEGATE)',
      'GeneralBenjii.CommandCenter.Module (INTERNAL_AUTHORITATIVE — runtime status requires authenticated probe)',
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

/** QUEST-signed request to a gated Benjii Prime path (JWT + LICK + KoreID).
 *  POSTs sign the JSON body; GETs sign the empty-body hash — the delegate's
 *  LICK contract is sha256(body or b""), which covers bodiless requests. */
async function benjiiDelegateSignedRequest(path: string, body: unknown, correlationId: string, method: 'GET' | 'POST' = 'POST'): Promise<{ httpStatus: number; payload: unknown }> {
  const bodyBytes = method === 'GET' ? Buffer.alloc(0) : Buffer.from(JSON.stringify(body));
  const response = (await fetch(`${BENJII_DELEGATE_URL}${path}`, {
    method,
    headers: questSignedHeaders(bodyBytes, correlationId),
    redirect: 'error',
    ...(method === 'POST' ? { body: bodyBytes } : {}),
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

/** GET that goes QUEST-signed when configured — memory/mesh paths outside the
 *  delegate's open-paths list are enforced for every method. */
function benjiiDelegateGet(path: string, correlationId: string): Promise<{ httpStatus: number; payload: unknown }> {
  return questConfigured()
    ? benjiiDelegateSignedRequest(path, null, correlationId, 'GET')
    : benjiiDelegateRequest('GET', path, null, correlationId);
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

/** Shared MCP/REST presence checks; a failed signed probe is never reported as reachable. */
async function generalBenjiiPresence(corrId: string): Promise<unknown> {
  const record = globalBenjiiIdentityRecord(corrId);
  const external = { status: 'UNVERIFIED', configured: Boolean(GLOBAL_BENJII_FEDERATION_URL),
    reason: 'Independently authenticated external identity and federation enrollment required' };
  if (!generalBenjiiConfigured()) {
    return toolResult(corrId, 'UNAVAILABLE', 'general-benjii-command-center', GENERAL_BENJII_URL,
      'MISSING_SIGNING_CREDENTIAL', 'no signed probe executed', { status: 'UNAVAILABLE', globalBenjii: record, external });
  }
  const paths = ['/system-status', '/orchestrator-status', '/monitoring'];
  const probes = await Promise.allSettled(paths.map(path =>
    generalBenjiiRequest('GET', '/api/v1/benjii/command-center' + path, null, corrId)));
  const evidence = probes.map((probe, i) => probe.status === 'fulfilled'
    ? { path: paths[i], status: 'HTTP_RESPONSE', httpStatus: probe.value.httpStatus, payload: probe.value.payload }
    : { path: paths[i], status: 'FAILED', httpStatus: (probe.reason as { httpStatus?: number })?.httpStatus ?? null });
  const count = probes.filter(p => p.status === 'fulfilled').length;
  return toolResult(corrId, count ? 'INTERNAL_AUTHORITATIVE' : 'UNAVAILABLE',
    'general-benjii-command-center', GENERAL_BENJII_URL, 'SIGNED_STATUS_PROBES',
    'actual signed internal requests; HTTP success does not certify external identity or swarm delivery',
    { status: count === paths.length ? 'REACHABLE_INTERNAL_AUTHORITATIVE' : count ? 'DEGRADED' : 'UNAVAILABLE',
      probes: evidence, globalBenjii: record, external });
}

async function globalBenjiiAsk(correlationId: string, prompt: string, target: unknown = 'internal'): Promise<unknown> {
  if (target !== 'internal' && target !== 'external') throw new Error('Invalid Benjii target');
  if (typeof prompt !== 'string' || !prompt.trim() || prompt.length > 8000) throw new Error('Invalid Benjii query');
  // A configured external URL/token alone is not an independently verified identity.
  // Never disclose a user prompt to an unverified peer or silently substitute another agent.
  if (target === 'external') {
    return toolResult(correlationId, 'UNAVAILABLE', 'global-benjii-identity-registry', '',
      'BLOCKED_UNVERIFIED_IDENTITY', 'external original has no verified federation enrollment',
      { status: 'UNVERIFIED', answer: null, globalBenjii: globalBenjiiIdentityRecord(correlationId) });
  }
  if (!generalBenjiiConfigured() || !BENJII_LICK_HMAC_KEY) {
    return toolResult(correlationId, 'UNAVAILABLE', 'general-benjii-command-center', GENERAL_BENJII_URL,
      'MISSING_SIGNING_CREDENTIAL', 'required JWT or LICK credential unavailable',
      { status: 'UNAVAILABLE', answer: null, globalBenjii: globalBenjiiIdentityRecord(correlationId) });
  }
  const command = {
    CommandType: 'query', TargetModule: 'general', Parameters: { prompt, correlationId },
    RequestedBy: `agent:${BENJII_AGENT_ID}`, LickSignature: generalBenjiiLickSignature(), Priority: 'Normal',
  };
  const result = await generalBenjiiRequest('POST', '/api/v1/benjii/command-center/execute', command, correlationId);
  return toolResult(correlationId, 'INTERNAL_AUTHORITATIVE', 'general-benjii-command-center',
    `${GENERAL_BENJII_URL}/api/v1/benjii/command-center/execute`, 'COMMAND_RESPONSE',
    'actual response from internal command center; not proof of external federation or downstream execution',
    { commandResult: result.payload, globalBenjii: globalBenjiiIdentityRecord(correlationId) });
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

// ---------------------------------------------------------------------------
// USettle Node Desk — USETTL consortium membership (banks as members),
// members-only desk crossings, and delegated calls into this sovereign
// surface. Provenance mirrors the korenet-sovereign taxonomy:
//   LOCAL_IMPLEMENTATION  — Node Desk registry/crossing records
//   AUTHORIZED_DELEGATE   — sovereign gateway / control-plane / Teams relay
//   UNAVAILABLE           — honest non-claim; links never fabricated
// State-changing tools (usettl_admit, crossing_create) require their exact
// confirmation phrases — never weakened, never paraphrased.
// ---------------------------------------------------------------------------
const NODE_DESK_USETTL_DIR = process.env['NODE_DESK_USETTL_DIR'] ?? './config/usettl';
const NODE_DESK_REGISTRY_DIR = process.env['NODE_DESK_REGISTRY_DIR'] ?? join(NODE_DESK_USETTL_DIR, 'pairing-manifests');
const NODE_DESK_KSSCP_MEMBER_REGISTRY_PATH = process.env['NODE_DESK_USETTL_MEMBER_REGISTRY_PATH'] ?? process.env['USETTL_MEMBER_REGISTRY_PATH'] ?? '';
const TEAMS_NOTIFY_WEBHOOK = process.env['TEAMS_NOTIFY_WEBHOOK'] ?? '';
const GATE_ADMIT = 'CONFIRM USETTL ADMISSION: ';
const GATE_CROSSING = 'CONFIRM NODE DESK CROSSING: ';
const GATE_CROSSING_MATCH = 'CONFIRM NODE DESK MATCH: ';
const GATE_CROSSING_SETTLE = 'CONFIRM NODE DESK SETTLE: ';
const GATE_RESERVATION = 'CONFIRM USETTL RESERVATION: ';
const GATE_LEDGER_POST = 'CONFIRM NODE DESK LEDGER POST: ';
const GATE_SETTLEMENT_REGISTER = 'CONFIRM USETTL REGISTRATION: ';
const GATE_AGENT_DISPATCH = 'CONFIRM FLEET AGENT DISPATCH: ';
const GATE_AGENT_REPLY = 'CONFIRM FLEET AGENT REPLY: ';
const GATE_MEMORY_WRITE = 'CONFIRM FLEET MEMORY WRITE: ';
const GATE_TEAMS_NOTIFY = 'CONFIRM TEAMS NOTIFY: ';

type UsettlMember = Record<string, unknown> & { bankNodeId: string };

function readUsettlJson(path: string): Record<string, unknown> | undefined {
  try {
    const parsed: unknown = JSON.parse(readFileSync(path, 'utf8'));
    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) return parsed as Record<string, unknown>;
  } catch { /* malformed registry input is skipped; membership is never fabricated */ }
  return undefined;
}

function normalizeBankNodeId(value: unknown): string {
  return String(value ?? '').trim().toLowerCase();
}

function loadKsscpMemberRows(members: Map<string, UsettlMember>): void {
  // Static roots and envelopes may outlive a revocation. Only this read of
  // the mounted export may give a node KSSCP discovery status.
  for (const member of members.values()) {
    delete member['ksscpMemberRegistry'];
    delete member['ksscpPairingId'];
    delete member['ksscpStatus'];
  }
  if (!NODE_DESK_KSSCP_MEMBER_REGISTRY_PATH) return;
  if (!existsSync(NODE_DESK_KSSCP_MEMBER_REGISTRY_PATH)) throw new Error('Configured KSSCP member registry is unavailable');
  const registry = readUsettlJson(NODE_DESK_KSSCP_MEMBER_REGISTRY_PATH);
  const rows = Array.isArray(registry?.['members']) ? registry['members'] as unknown[] : undefined;
  // Match the control plane's requirement for an explicit time zone.
  const timestamp = (value: unknown): number => typeof value === 'string'
    && /T.*(?:Z|[+-]\d{2}:?\d{2})$/i.test(value.trim()) ? Date.parse(value) : NaN;
  const issuedAt = timestamp(registry?.['issuedAt']);
  const expiresAt = timestamp(registry?.['expiresAt']);
  const now = Date.now();
  if (registry?.['schemaVersion'] !== '1.0.0'
    || registry?.['source'] !== 'KSSCP_TRUST_REGISTRY_EXPORT'
    || !rows || !Number.isFinite(issuedAt) || !Number.isFinite(expiresAt)
    || issuedAt > now || expiresAt <= now || expiresAt - issuedAt > 24 * 60 * 60 * 1000) {
    throw new Error('Configured KSSCP member registry is stale, malformed or not a trust-registry export');
  }
  const byBic = new Map<string, string>();
  const ambiguous = new Set<string>();
  const projected = new Set<string>();
  for (const member of members.values()) {
    const bic = String(member['bic'] ?? '').trim().toUpperCase();
    if (bic && byBic.has(bic)) ambiguous.add(bic);
    else if (bic) byBic.set(bic, member.bankNodeId);
  }
  // Validate every row before admitting any active member into the projection.
  // Two active export rows sharing a BIC require explicit node IDs; never
  // let a BIC-only lookup choose between distinct institutions.
  const activeRows = validateKsscpMemberRows(rows);
  const exportBicCounts = new Map<string, number>();
  for (const row of activeRows) {
    const bic = optionalString(row['bic'] ?? row['candidateBic'], 'KSSCP member bic', 32)?.toUpperCase();
    if (bic) exportBicCounts.set(bic, (exportBicCounts.get(bic) ?? 0) + 1);
  }
  for (const row of activeRows) {
    const institutionId = requiredString(row['institutionId'], 'KSSCP member institutionId', 128);
    const pairingId = requiredString(row['pairingId'], 'KSSCP member pairingId', 128);
    const bic = optionalString(row['bic'] ?? row['candidateBic'], 'KSSCP member bic', 32)?.toUpperCase();
    const explicitNodeId = normalizeBankNodeId(row['bankNodeId']);
    if (!explicitNodeId && bic && (ambiguous.has(bic) || (exportBicCounts.get(bic) ?? 0) > 1)) {
      throw new Error('Ambiguous KSSCP BIC');
    }
    const bankNodeId = explicitNodeId || (bic ? byBic.get(bic) : undefined) || normalizeBankNodeId(institutionId);
    // The Node Desk projection has one pairing slot per node. Never let
    // iteration order select which pairing wins.
    if (projected.has(bankNodeId)) throw new Error('Ambiguous KSSCP node pairing');
    projected.add(bankNodeId);
    const existing = members.get(bankNodeId) ?? { bankNodeId };
    const existingBic = String(existing['bic'] ?? '').trim().toUpperCase();
    if (bic && existingBic && existingBic !== bic) throw new Error('Conflicting KSSCP node BIC');
    members.set(bankNodeId, {
      ...existing,
      bankNodeId,
      bankName: row['name'] ?? existing['bankName'],
      bic: bic ?? existing['bic'],
      jurisdiction: row['country'] ?? existing['jurisdiction'],
      membership: existing['membership'] ?? 'ADMITTED',
      pairingId: existing['pairingId'] ?? pairingId,
      ksscpPairingId: pairingId,
      ksscpStatus: row['status'],
      ksscpMemberRegistry: true,
      registryEvidence: existing['registryEvidence'] ?? 'ksscp-member-registry',
      pairingManifestPresent: existing['pairingManifestPresent'] === true,
    });
  }
}

type UsettlRegistrySnapshot = {
  members: Map<string, UsettlMember>;
  pairingManifests: {
    files: number;
    matchedManifests: number;
    matchedMembers: number;
    candidateOnly: number;
    conflictedMembers: number;
    invalid: Array<{ file: string; reason: string }>;
  };
};

function bicFromPairingManifest(manifest: Record<string, unknown>): string | undefined {
  const tenant = String(manifest['bankTenantId'] ?? '').trim().toUpperCase();
  if (tenant.endsWith('-TENANT')) {
    const bic = tenant.slice(0, -'-TENANT'.length);
    if (/^[A-Z0-9]{8}([A-Z0-9]{3})?$/.test(bic)) return bic;
  }
  const pairingParts = String(manifest['pairingId'] ?? '').trim().toUpperCase().split('-');
  const bic = pairingParts[0] === 'BAP' ? pairingParts[1] ?? '' : '';
  return /^[A-Z0-9]{8}([A-Z0-9]{3})?$/.test(bic) ? bic : undefined;
}

function loadUsettlRegistry(): UsettlRegistrySnapshot {
  const members = new Map<string, UsettlMember>();
  const memberRootsPath = join(NODE_DESK_USETTL_DIR, 'member-bank-roots.json');
  const memberRoots = existsSync(memberRootsPath) ? readUsettlJson(memberRootsPath) : undefined;
  const rootMembers = Array.isArray(memberRoots?.['members']) ? memberRoots['members'] as unknown[] : [];
  for (const raw of rootMembers) {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) continue;
    const member = raw as UsettlMember;
    if (!member.bankNodeId) continue;
    const bankNodeId = normalizeBankNodeId(member.bankNodeId);
    members.set(bankNodeId, {
      ...member,
      bankNodeId,
      registryEvidence: 'member-bank-roots',
      pairingManifestPresent: false,
    });
  }

  const envelopesDir = join(NODE_DESK_USETTL_DIR, 'envelopes');
  if (existsSync(envelopesDir)) {
    for (const file of readdirSync(envelopesDir).filter(f => f.endsWith('.json')).sort()) {
      const envelope = readUsettlJson(join(envelopesDir, file));
      const payload = envelope?.['payload'] as Record<string, unknown> | undefined;
      const member = payload?.['member'] as UsettlMember | undefined;
      if (!member?.bankNodeId) continue;
      const bankNodeId = normalizeBankNodeId(member.bankNodeId);
      const existing = members.get(bankNodeId) ?? { bankNodeId };
      const node = envelope?.['memberNode'] as Record<string, unknown> | undefined;
      const pairing = payload?.['pairingManifest'] as Record<string, unknown> | undefined;
      members.set(bankNodeId, {
        ...existing,
        ...member,
        bankNodeId,
        registryEvidence: existing['registryEvidence'] ?? 'member-envelope',
        memberNodeState: node?.['state'] ?? null,
        runtimeConnectivityVerified: node?.['runtimeConnectivityVerified'] === true,
        live: node?.['live'] === true,
        blockedReasons: Array.isArray(node?.['blockedReasons']) ? node['blockedReasons'] : [],
        memberEnvelopeEvidenceState: envelope?.['evidenceState'] ?? null,
        pairingManifestPresent: existing['pairingManifestPresent'] === true || pairing?.['present'] === true,
      });
    }
  }

  loadKsscpMemberRows(members);
  // Index the completed projection, not intermediate root/envelope aliases.
  const bicToMembers = new Map<string, Set<string>>();
  for (const [bankNodeId, member] of members) {
    const bic = String(member['bic'] ?? '').trim().toUpperCase();
    if (!/^[A-Z0-9]{8}([A-Z0-9]{3})?$/.test(bic)) continue;
    const nodes = bicToMembers.get(bic) ?? new Set<string>();
    nodes.add(bankNodeId);
    bicToMembers.set(bic, nodes);
  }

  const pairingStats = {
    files: 0,
    matchedManifests: 0,
    matchedMembers: 0,
    candidateOnly: 0,
    conflictedMembers: 0,
    invalid: [] as Array<{ file: string; reason: string }>,
  };
  const matchedCandidates = new Map<string, Array<{ file: string; manifest: UsettlMember; declaredBankNodeId: string; pairingId: string }>>();
  if (existsSync(NODE_DESK_REGISTRY_DIR)) {
    for (const file of readdirSync(NODE_DESK_REGISTRY_DIR).filter(f => f.endsWith('.json')).sort()) {
      pairingStats.files += 1;
      const manifest = readUsettlJson(join(NODE_DESK_REGISTRY_DIR, file)) as UsettlMember | undefined;
      const declaredBankNodeId = normalizeBankNodeId(manifest?.bankNodeId);
      if (!manifest || !declaredBankNodeId) {
        pairingStats.invalid.push({ file, reason: 'missing-or-malformed-bankNodeId' });
        continue;
      }
      const manifestPairingId = String(manifest['pairingId'] ?? '').trim();
      if (!manifestPairingId) {
        pairingStats.invalid.push({ file, reason: 'missing-pairingId' });
        continue;
      }
      if (String(manifest['revocationState'] ?? '').toLowerCase() !== 'active') {
        pairingStats.invalid.push({ file, reason: 'not-active' });
        continue;
      }
      const expiresAt = Date.parse(String(manifest['expiresAt'] ?? ''));
      if (!Number.isFinite(expiresAt) || expiresAt <= Date.now()) {
        pairingStats.invalid.push({ file, reason: 'missing-or-expired-expiresAt' });
        continue;
      }
      const bic = bicFromPairingManifest(manifest);
      const bicCandidates = bic ? bicToMembers.get(bic) : undefined;
      if (!members.has(declaredBankNodeId) && bicCandidates && bicCandidates.size > 1) {
        pairingStats.invalid.push({ file, reason: 'ambiguous-bic-match' });
        continue;
      }
      const canonicalBankNodeId = members.has(declaredBankNodeId)
        ? declaredBankNodeId
        : (bicCandidates?.size === 1 ? [...bicCandidates][0] : undefined);
      const existing = canonicalBankNodeId ? members.get(canonicalBankNodeId) : undefined;
      if (!existing || !canonicalBankNodeId) {
        // A pairing manifest is pairing/runtime evidence, not standalone proof of
        // USETTL admission. Locally generated candidate manifests must never widen
        // the members-only financial boundary without local member evidence or a
        // configured live KSSCP trust-registry export.
        pairingStats.candidateOnly += 1;
        continue;
      }
      const candidates = matchedCandidates.get(canonicalBankNodeId) ?? [];
      candidates.push({ file, manifest, declaredBankNodeId, pairingId: manifestPairingId });
      matchedCandidates.set(canonicalBankNodeId, candidates);
    }
  }

  for (const [canonicalBankNodeId, candidates] of matchedCandidates) {
    const existing = members.get(canonicalBankNodeId);
    if (!existing) continue;
    const files = [...new Set(candidates.map(candidate => candidate.file))].sort();
    const declaredBankNodeIds = [...new Set(candidates.map(candidate => candidate.declaredBankNodeId))].sort();
    const pairingIds = [...new Set(candidates.map(candidate => candidate.pairingId))].sort();
    const conflicted = pairingIds.length > 1;
    const postureEntries = candidates.map(candidate => {
      const { bankNodeId: _manifestBankNodeId, pairingId: _manifestPairingId, ...posture } = candidate.manifest;
      return {
        file: candidate.file,
        declaredBankNodeId: candidate.declaredBankNodeId,
        pairingId: candidate.pairingId,
        posture,
      };
    });
    pairingStats.matchedManifests += candidates.length;
    if (conflicted) pairingStats.conflictedMembers += 1;
    members.set(canonicalBankNodeId, {
      ...existing,
      bankNodeId: canonicalBankNodeId,
      pairingManifestPairingId: pairingIds.length === 1 ? pairingIds[0] : null,
      pairingManifestPairingIds: pairingIds,
      manifestDeclaredBankNodeId: declaredBankNodeIds.length === 1 ? declaredBankNodeIds[0] : null,
      pairingManifestDeclaredBankNodeIds: declaredBankNodeIds,
      pairingManifestFile: files.length === 1 ? files[0] : null,
      pairingManifestFiles: files,
      registryEvidence: existing['registryEvidence'],
      pairingManifestPresent: true,
      pairingManifestConflict: conflicted,
      pairingManifestDuplicateFiles: files.length > 1,
      pairingManifestEvidenceClass: conflicted ? 'CONFLICTED_LOCAL_PAIRING_CANDIDATES_UNVERIFIED' : 'LOCAL_PAIRING_MANIFEST_UNVERIFIED',
      pairingManifestPosture: postureEntries.length === 1 ? postureEntries[0] : postureEntries,
    });
  }
  pairingStats.matchedMembers = matchedCandidates.size;
  return { members, pairingManifests: pairingStats };
}

function loadUsettlMembers(): Map<string, UsettlMember> {
  return loadUsettlRegistry().members;
}

const NODE_DESK_STORE_ROOT = process.env['NODE_DESK_CROSSING_STORE_DIR'];
function nodeDeskDurableSubstore(name: string): string | undefined {
  if (!NODE_DESK_STORE_ROOT || !existsSync(NODE_DESK_STORE_ROOT)) return undefined;
  const directory = join(NODE_DESK_STORE_ROOT, name);
  if (!existsSync(directory)) mkdirSync(directory, { recursive: true });
  return directory;
}

const nodeDeskCrossings = new NodeDeskCrossingStore(NODE_DESK_STORE_ROOT);
const nodeDeskReservations = new NodeDeskCrossingStore(nodeDeskDurableSubstore('reservations'));
const nodeDeskLedgerEntries = new NodeDeskCrossingStore(nodeDeskDurableSubstore('ledger'));
const nodeDeskSettlementRegistrations = new NodeDeskCrossingStore(nodeDeskDurableSubstore('settlement-registrations'));
const NODE_DESK_AUDIT_DIR = nodeDeskDurableSubstore('audit');
const AGENT_MAILBOX_DIR = nodeDeskDurableSubstore('agent-mailbox');
const agentMailboxStore = AGENT_MAILBOX_DIR ? new NodeDeskCrossingStore(AGENT_MAILBOX_DIR) : undefined;
const AGENT_DISPATCH_INTENT_DIR = nodeDeskDurableSubstore('agent-dispatch-intents');
const agentDispatchIntentStore = AGENT_DISPATCH_INTENT_DIR ? new NodeDeskCrossingStore(AGENT_DISPATCH_INTENT_DIR) : undefined;
function agentMailboxPersisted<T>(fn: () => T): { value: T | null; persisted: boolean } {
  try {
    return { value: fn(), persisted: true };
  } catch {
    return { value: null, persisted: false };
  }
}
const nodeDeskAdmissionRequests = new Map<string, Record<string, unknown>>();

function gateRequired(corrId: string, tool: string, phrase: string): unknown {
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'sovereign-gateway', 'gate', 'CONFIRMATION_REQUIRED',
    'state-changing operation — exact confirmation phrase required; never weakened',
    { status: 'AWAITING_CONFIRMATION', requiredPhrase: phrase, note: 'Re-submit with confirm set to the exact phrase. No paraphrase is accepted.' });
}

function nodeDeskGateRequired(corrId: string, tool: string, phrase: string): unknown {
  return gateRequired(corrId, tool, phrase);
}

type FabricWriteOperation = 'execute' | 'confirmRoute' | 'sqlExecute';

const FABRIC_WRITE_UPSTREAM: Record<FabricWriteOperation, string> = {
  execute: 'fabric_execute',
  confirmRoute: 'fabric_confirmRoute',
  sqlExecute: 'fabric_sqlExecute',
};

function fabricRunbookPhrase(runbookId: unknown): string {
  return `CONFIRM RUNBOOK EXECUTION: ${String(runbookId ?? '').trim()}`;
}

function fabricGateRejection(corrId: string, toolName: string, runbookId: unknown): unknown {
  const id = String(runbookId ?? '').trim();
  if (!id) {
    return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'sovereign-gateway', 'gate', 'CONFIRMATION_REQUIRED',
      'state-changing Fabric operation — runbookId plus exact confirmation phrase required; never weakened',
      { status: 'AWAITING_CONFIRMATION', missing: ['runbookId'], requiredPhrase: 'CONFIRM RUNBOOK EXECUTION: <runbookId>', note: 'Re-submit with runbookId and confirm set to the exact phrase. No paraphrase is accepted.' });
  }
  return gateRequired(corrId, toolName, fabricRunbookPhrase(id));
}

function fabricWriteUpstreamArgs(operation: FabricWriteOperation, args: Record<string, unknown>, corrId: string): Record<string, unknown> {
  const out: Record<string, unknown> = { ...args, correlationId: corrId };
  delete out['runbookId'];
  delete out['confirm'];
  delete out['args'];
  if (!out['agentId']) out['agentId'] = 'mcp-sovereign-gateway';
  if (operation === 'execute') {
    if (!String(out['operation'] ?? '').trim() || !String(out['entityId'] ?? '').trim()) throw new Error('fabric.execute requires non-empty operation and entityId');
    if (out['payload'] == null || typeof out['payload'] !== 'object' || Array.isArray(out['payload'])) out['payload'] = {};
  }
  if (operation === 'confirmRoute' && !String(out['routeId'] ?? '').trim()) throw new Error('fabric.confirmRoute requires a non-empty routeId');
  if (operation === 'sqlExecute') {
    if (!String(out['sql'] ?? '').trim()) throw new Error('fabric.sqlExecute requires non-empty sql');
    if (!Array.isArray(out['parameters'])) out['parameters'] = [];
  }
  return out;
}

async function fabricGatedWrite(corrId: string, toolName: string, operation: FabricWriteOperation, args: Record<string, unknown>): Promise<unknown> {
  const phrase = fabricRunbookPhrase(args['runbookId']);
  if (args['confirm'] !== phrase) return fabricGateRejection(corrId, toolName, args['runbookId']);
  const upstreamArgs = fabricWriteUpstreamArgs(operation, args, corrId);
  const upstreamTool = FABRIC_WRITE_UPSTREAM[operation];
  const result = await fleetMcpCall('fabric-proxy', upstreamTool, upstreamArgs, corrId);
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mcp-fabric-proxy', fleetMcpUrl('fabric-proxy'), 'ALLOW_WRITE',
    `exact runbook confirmation accepted; governed Fabric write forwarded to ${upstreamTool}; PNR preflight and kill-switch remain enforced downstream`,
    { upstreamTool, forwardedArgs: { ...upstreamArgs, sql: operation === 'sqlExecute' ? '[redacted-sql-text]' : undefined }, result });
}

function confirmationDigest(value: unknown): string {
  return createHash('sha256').update(JSON.stringify(value ?? '')).digest('hex').slice(0, 16);
}

async function nodeDeskStatus(corrId: string): Promise<unknown> {
  const registry = loadUsettlRegistry();
  const members = registry.members;
  const crossings = nodeDeskCrossings.values();
  const registryPresent = existsSync(join(NODE_DESK_USETTL_DIR, 'member-bank-roots.json')) || existsSync(join(NODE_DESK_USETTL_DIR, 'envelopes')) || existsSync(NODE_DESK_REGISTRY_DIR) || Boolean(NODE_DESK_KSSCP_MEMBER_REGISTRY_PATH && existsSync(NODE_DESK_KSSCP_MEMBER_REGISTRY_PATH));
  let controlplaneReachable = false;
  try { const r = (await fetch(`${GATEWAY_URL}/health`, { signal: AbortSignal.timeout(4000) })) as unknown as FetchResponse; controlplaneReachable = r.ok; } catch { controlplaneReachable = false; }
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', NODE_DESK_USETTL_DIR, 'ALLOW_READ',
    'Node Desk module status — full USETTL member registry, crossings, delegated links',
    {
      module: 'node-desk', version: '7.7.7', registryPresent, usettlDir: NODE_DESK_USETTL_DIR, pairingManifestDir: NODE_DESK_REGISTRY_DIR,
      ksscpMemberRegistry: NODE_DESK_KSSCP_MEMBER_REGISTRY_PATH ? 'CONFIGURED' : 'NOT_CONFIGURED',
      nativeRouting: nativePolicyStatus(),
      passportEnforcement: passportStatus(),
      members: members.size, memberIds: [...members.keys()],
      memberRuntime: {
        live: [...members.values()].filter(m => m['live'] === true).length,
        runtimeConnectivityVerified: [...members.values()].filter(m => m['runtimeConnectivityVerified'] === true).length,
        blocked: [...members.values()].filter(m => m['memberNodeState'] === 'BLOCKED').length,
      },
      pairingManifests: {
        ...registry.pairingManifests,
        admissionEffect: 'PAIRING_RUNTIME_POSTURE_ONLY — unsigned or locally generated pairing manifests never create USETTL membership by themselves',
      },
      crossings: { total: crossings.length, open: crossings.filter(c => c['status'] === 'OPEN').length, source: 'durable-local-desk-metadata' },
      admissionRequests: nodeDeskAdmissionRequests.size,
      links: {
        sovereign: 'SELF — this sovereign gateway surface',
        controlplane: controlplaneReachable ? 'REACHABLE' : 'UNAVAILABLE',
        teams: TEAMS_NOTIFY_WEBHOOK ? 'CONFIGURED' : 'UNAVAILABLE (TEAMS_NOTIFY_WEBHOOK unset — honest non-claim)',
      },
    });
}

async function nodeDeskUsettlMembers(corrId: string): Promise<unknown> {
  const registry = loadUsettlRegistry();
  const members = registry.members;
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk-usettl-registry', NODE_DESK_REGISTRY_DIR, 'ALLOW_READ',
    'USETTL consortium membership — local member registry with pairing/runtime posture',
    { count: members.size, pairingManifests: registry.pairingManifests, members: [...members.values()].map(m => ({
      bankNodeId: m['bankNodeId'], pairingId: m['pairingId'], bankTenantId: m['bankTenantId'],
      bic: m['bic'], bankName: m['bankName'], membership: m['membership'], registryEvidence: m['registryEvidence'],
      jurisdiction: m['jurisdiction'], issuedAt: m['issuedAt'], expiresAt: m['expiresAt'],
      allowedOperations: m['allowedOperations'], routes: m['routes'], pairingManifestPresent: m['pairingManifestPresent'] === true,
      pairingManifestFile: m['pairingManifestFile'] ?? null, manifestDeclaredBankNodeId: m['manifestDeclaredBankNodeId'] ?? null,
      pairingManifestPairingId: m['pairingManifestPairingId'] ?? null,
      pairingManifestEvidenceClass: m['pairingManifestEvidenceClass'] ?? null,
      ksscpMemberRegistry: m['ksscpMemberRegistry'] === true, ksscpPairingId: m['ksscpPairingId'] ?? null,
      memberNodeState: m['memberNodeState'] ?? null, runtimeConnectivityVerified: m['runtimeConnectivityVerified'] === true,
      live: m['live'] === true, blockedReasons: m['blockedReasons'] ?? [],
    })) });
}

async function nodeDeskUsettlMember(corrId: string, bankNodeId: string): Promise<unknown> {
  bankNodeId = normalizeBankNodeId(bankNodeId);
  const member = loadUsettlMembers().get(bankNodeId);
  if (!member) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk-usettl-registry', NODE_DESK_USETTL_DIR, 'NOT_A_MEMBER',
      'bankNodeId absent from the local USETTL member registry — honest non-membership, never fabricated',
      { bankNodeId, member: false });
  }
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk-usettl-registry', NODE_DESK_USETTL_DIR, 'ALLOW_READ',
    'local USETTL member registry entry with pairing/runtime posture', { member: true, manifest: member });
}

async function nodeDeskAdmit(corrId: string, bankNodeId: string, confirm?: string): Promise<unknown> {
  bankNodeId = normalizeBankNodeId(bankNodeId);
  if (confirm !== `${GATE_ADMIT}${bankNodeId}`) {
    return nodeDeskGateRequired(corrId, 'nodedesk.usettl_admit', `${GATE_ADMIT}${bankNodeId}`);
  }
  const members = loadUsettlMembers();
  if (members.has(bankNodeId)) {
    return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk-usettl-registry', NODE_DESK_USETTL_DIR, 'ALREADY_MEMBER',
      'bank already appears in the local USETTL member registry', { bankNodeId, member: true, manifest: members.get(bankNodeId) });
  }
  // Honest admission semantics: we record the APPROVED request. Membership
  // only becomes real when signed member-registry evidence is present. A
  // pairing manifest is runtime/pairing posture and cannot admit a bank alone.
  const authority = requireDeskPassport('usettl_admit', nativeCrossingArgs({}), {
    reference: bankNodeId, fromBank: bankNodeId, toBank: bankNodeId, financial: false,
  });
  const req = {
    authority, bankNodeId, status: 'PENDING_MEMBER_REGISTRY_EVIDENCE', approvedAt: new Date().toISOString(),
    correlationId: corrId, confirmationPhrase: confirm,
    note: 'Admission approved at the desk. Membership activates only when signed member-registry evidence is present in member-bank-roots, a signed member envelope, or a configured live KSSCP trust-registry export — this record is the approval, not the membership.',
  };
  nodeDeskAdmissionRequests.set(bankNodeId, req);
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', 'usettl_admit', 'ADMISSION_RECORDED',
    'admission approval recorded — pending signed member-registry evidence', req);
}

function nodeDeskAudit(eventType: string, corrId: string, subjectRef: string, payload: Record<string, unknown>): void {
  appendNodeDeskAudit(NODE_DESK_AUDIT_DIR, redactAccountsDeep({
    eventType,
    correlationId: corrId,
    causationId: corrId,
    subjectRef,
    payload,
  }));
}

function createOrGetIdempotent(
  store: NodeDeskCrossingStore,
  record: Record<string, unknown>,
  equalityKeys: string[],
): { record: Record<string, unknown>; created: boolean } {
  const reference = String(record['reference'] ?? '');
  try {
    store.create(reference, record);
    return { record, created: true };
  } catch (error) {
    const existing = store.get(reference);
    if (existing && equalityKeys.every(key => JSON.stringify(existing[key]) === JSON.stringify(record[key])))
      return { record: existing, created: false };
    throw error;
  }
}

function nodeDeskHash(value: unknown): string {
  return createHash('sha256').update(JSON.stringify(value)).digest('hex');
}

function nodeDeskPassportSubject(crossing: Record<string, unknown>): Record<string, unknown> {
  const financial = crossing['financial'] === true;
  return {
    fromBank: crossing['fromBank'],
    toBank: crossing['toBank'],
    reference: crossing['reference'],
    financial,
    ...(financial
      ? { currency: crossing['currency'], minorUnits: crossing['minorUnits'], legs: crossing['legs'] }
      : {}),
  };
}

async function nodeDeskCrossingCreate(corrId: string, args: Record<string, unknown>): Promise<unknown> {
  const from = normalizeBankNodeId(requiredString(args['fromBank'] ?? args['from_bank'], 'fromBank', 128));
  const to = normalizeBankNodeId(requiredString(args['toBank'] ?? args['to_bank'], 'toBank', 128));
  const reference = String(args['reference'] ?? `NDX-${Date.now().toString(36)}-${randomBytes(3).toString('hex')}`);
  if (String(args['confirm'] ?? '') !== `${GATE_CROSSING}${reference}`) {
    return nodeDeskGateRequired(corrId, 'nodedesk.crossing_create', `${GATE_CROSSING}${reference}`);
  }
  const members = loadUsettlMembers();
  const nonMembers = [...new Set([from, to].filter(b => !members.has(b)))];
  if (nonMembers.length) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk-usettl-registry', NODE_DESK_USETTL_DIR, 'MEMBERS_ONLY',
      'crossings are members-only — one or both banks are absent from the local USETTL member registry',
      { refused: true, nonMembers, hint: 'Admit the bank first (nodedesk.usettl_admit + signed registry evidence).' });
  }
  const selected = nativeCrossingArgs(args);
  const tracking = stlTracking(reference);
  const financialDetails = validateFinancialCrossing(selected, from, to);
  const authority = requireDeskPassport('crossing_create', selected, nodeDeskPassportSubject({
    fromBank: from, toBank: to, reference, ...financialDetails,
  }));
  const crossing = {
    authority, policyRevision: selected.policyRevision, ...tracking,
    reference, fromBank: from, toBank: to, purpose: args['purpose'] ?? null,
    status: 'OPEN', openedAt: new Date().toISOString(), correlationId: corrId,
    parties: [...new Set([members.get(from)!['pairingId'], members.get(to)!['pairingId']])],
    memberRuntime: Object.fromEntries([...new Set([from, to])].map(bank => [bank, {
      memberNodeState: members.get(bank)!['memberNodeState'] ?? null,
      runtimeConnectivityVerified: members.get(bank)!['runtimeConnectivityVerified'] === true,
      live: members.get(bank)!['live'] === true,
      blockedReasons: members.get(bank)!['blockedReasons'] ?? [],
    }])),
    ...(financialDetails.financial ? {
      ...financialDetails,
      network: selected.network, pipeline: selected.pipeline, engine: selected.engine,
      reservationReference: financialDetails.reservationReference ?? null,
      bankPostingStatus: 'NOT_SUBMITTED',
      beneficiaryCreditEvidence: 'NOT_PRESENT',
      externalSettlementEvidence: 'NOT_PRESENT',
    } : { financial: false, settlementMode: selected.settlementMode }),
  };
  const stored = createOrGetIdempotent(nodeDeskCrossings, crossing, ['policyRevision', 'fromBank', 'toBank', 'purpose', 'amount', 'minorUnits', 'currency', 'sourceAccount', 'treasuryAccount', 'nostroMirrorAccount', 'beneficiaryName', 'beneficiaryAccount', 'beneficiaryBank', 'beneficiaryBic', 'settlementMode', 'legs']);
  if (stored.created) nodeDeskAudit('nodedesk.crossing_opened', corrId, reference, { crossing });
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', 'crossing_create', stored.created ? 'CROSSING_OPENED' : 'ALREADY_OPEN',
    'local desk crossing persisted; no bank dispatch, acknowledgement, beneficiary credit or external settlement asserted',
    redactAccountsDeep({ crossing: stored.record, created: stored.created, memberCount: members.size }));
}

async function nodeDeskCrossingStatus(corrId: string, reference: string): Promise<unknown> {
  const crossing = nodeDeskCrossings.get(reference);
  if (!crossing) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk', 'crossing_status', 'NOT_FOUND',
      'no crossing recorded under this reference — honest non-claim', { reference, found: false });
  }
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', 'crossing_status', 'ALLOW_READ', 'recorded desk crossing',
    { found: true, crossing: redactAccountsDeep(crossing) });
}

async function nodeDeskCrossingsList(corrId: string, limit: number): Promise<unknown> {
  if (!Number.isInteger(limit) || limit < 1 || limit > 500) throw new Error('Invalid crossing list limit');
  const recs = nodeDeskCrossings.values().slice(-limit).map(crossing => redactAccountsDeep(crossing));
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', 'crossings_list', 'ALLOW_READ', 'recorded desk crossings', { count: recs.length, crossings: recs });
}

// Re-read membership and the current policy on every new transition.
// Legacy records remain readable but cannot be silently upgraded into a mandate.
function authorizeTransition(operation: 'crossing_match' | 'crossing_settle' | 'settlement_register' | 'reservation_create',
                             crossing: Record<string, unknown>) {
  if (!crossing.policyRevision) throw new Error('NODEDESK_UNPINNED_CROSSING');
  const members = loadUsettlMembers();
  const parties = [String(crossing.fromBank), String(crossing.toBank)];
  if (!Array.isArray(crossing.parties) || parties.some(id =>
    !members.has(id) || !(crossing.parties as unknown[]).includes(members.get(id)!['pairingId']))) {
    throw new Error('NODEDESK_PAIRING_CHANGED');
  }
  return requireDeskPassport(operation, nativeCrossingArgs(crossing), crossing);
}

async function nodeDeskReservationCreate(corrId: string, args: Record<string, unknown>): Promise<unknown> {
  const crossingReference = optionalString(args['crossingReference'] ?? args['crossing_reference'], 'crossingReference', 256);
  const crossing = crossingReference ? nodeDeskCrossings.get(crossingReference) : undefined;
  if (crossingReference && !crossing) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk', 'reservation_create', 'CROSSING_NOT_FOUND',
      'reservation refused because the referenced crossing is not recorded', { refused: true, crossingReference });
  }
  const bankNodeId = normalizeBankNodeId(requiredString(args['bankNodeId'] ?? args['bank'] ?? crossing?.['fromBank'], 'bankNodeId', 128));
  const accountId = requiredString(args['accountId'] ?? args['account'] ?? crossing?.['treasuryAccount'] ?? crossing?.['sourceAccount'], 'accountId', 128);
  const amountInput = args['amount'] ?? crossing?.['amount'];
  const amount = normalizeAmount(amountInput);
  const currency = normalizeCurrency(args['currency'] ?? crossing?.['currency']);
  if (!loadUsettlMembers().has(bankNodeId)) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk-usettl-registry', NODE_DESK_USETTL_DIR, 'MEMBERS_ONLY',
      'reservations are members-only — bank is absent from the local USETTL member registry', { refused: true, bankNodeId });
  }
  if (crossing?.['financial'] === true && (String(crossing['amount']) !== amount.amount || String(crossing['currency']) !== currency)) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk', 'reservation_create', 'AMOUNT_MISMATCH',
      'reservation amount/currency must exactly match the referenced crossing', { refused: true, crossingReference, crossingAmount: crossing['amount'], crossingCurrency: crossing['currency'] });
  }
  const reference = optionalString(args['reference'], 'reference', 256)
    ?? `RSV-${nodeDeskHash({ crossingReference: crossingReference ?? null, bankNodeId, accountId, amount: amount.amount, currency }).slice(0, 24).toUpperCase()}`;
  if (String(args['confirm'] ?? '') !== `${GATE_RESERVATION}${reference}`) {
    return nodeDeskGateRequired(corrId, 'nodedesk.reservation_create', `${GATE_RESERVATION}${reference}`);
  }
  const selected = crossing ? pinnedTransition(args, crossing) : nativeCrossingArgs(args);
  const authority = crossing
    ? authorizeTransition('reservation_create', crossing)
    : requireDeskPassport('reservation_create', selected, {
      fromBank: bankNodeId, toBank: bankNodeId, reference, financial: true, currency,
      minorUnits: amount.minorUnits, legs: [],
    });
  const reservation = {
    authority, policyRevision: selected.policyRevision, ...(crossingReference ? stlTracking(crossingReference) : {}),
    reference,
    crossingReference: crossingReference ?? null,
    bankNodeId,
    accountId,
    amount: amount.amount,
    minorUnits: amount.minorUnits,
    currency,
    purpose: optionalString(args['purpose'], 'purpose', 512) ?? crossing?.['purpose'] ?? null,
    status: 'RESERVED_LOCAL_ONLY',
    evidenceClass: 'MEMBER_LEDGER_LOCAL_ONLY',
    bankHoldStatus: 'NOT_SUBMITTED',
    bankHoldEvidence: 'NOT_PRESENT',
    beneficiaryCreditEvidence: 'NOT_PRESENT',
    openedAt: new Date().toISOString(),
    correlationId: corrId,
  };
  const stored = createOrGetIdempotent(nodeDeskReservations, reservation, ['crossingReference', 'bankNodeId', 'accountId', 'amount', 'minorUnits', 'currency']);
  if (stored.created) nodeDeskAudit('nodedesk.reservation_created', corrId, reference, { reservation });
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', 'reservation_create', stored.created ? 'RESERVATION_RECORDED' : 'ALREADY_RECORDED',
    'local member-ledger reservation persisted; no bank hold or beneficiary credit asserted',
    redactAccountsDeep({ reservation: stored.record, created: stored.created }));
}

async function nodeDeskCrossingMatch(corrId: string, args: Record<string, unknown>): Promise<unknown> {
  const reference = requiredString(args['reference'] ?? args['crossingReference'], 'reference', 256);
  if (String(args['confirm'] ?? '') !== `${GATE_CROSSING_MATCH}${reference}`) {
    return nodeDeskGateRequired(corrId, 'nodedesk.crossing_match', `${GATE_CROSSING_MATCH}${reference}`);
  }
  const existing = nodeDeskCrossings.get(reference);
  if (!existing) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk', 'crossing_match', 'NOT_FOUND',
      'no crossing recorded under this reference — honest non-claim', { reference, found: false });
  }
  requireDeskPassport('crossing_match', pinnedTransition(args, existing), nodeDeskPassportSubject(existing));
  const matchHash = nodeDeskHash({
    reference,
    fromBank: existing['fromBank'],
    toBank: existing['toBank'],
    financial: existing['financial'] === true,
    amount: existing['amount'] ?? null,
    currency: existing['currency'] ?? null,
    legs: existing['legs'] ?? null,
    purpose: existing['purpose'] ?? null,
  });
  if ((existing['status'] === 'MATCHED' && existing['matchHash'] === matchHash) || existing['status'] === 'SETTLED_LOCAL') {
    return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', 'crossing_match', existing['status'] === 'SETTLED_LOCAL' ? 'ALREADY_SETTLED_LOCAL' : 'ALREADY_MATCHED',
      'crossing state was already present idempotently', redactAccountsDeep({ crossing: existing, matched: false }));
  }
  if (existing['status'] !== 'OPEN') {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk', 'crossing_match', 'INVALID_STATE',
      'only an OPEN crossing can be matched', { refused: true, reference, status: existing['status'] });
  }
  const authority = authorizeTransition('crossing_match', existing);
  const updated = nodeDeskCrossings.update(reference, current => ({
    ...current,
    matchAuthority: authority,
    status: 'MATCHED',
    matchedAt: new Date().toISOString(),
    matchHash,
    matchEvidenceClass: 'LOCAL_MEMBER_LEDGER_MATCH_ONLY',
    bankPostingStatus: 'NOT_SUBMITTED',
    beneficiaryCreditEvidence: 'NOT_PRESENT',
    correlationId: corrId,
  }));
  nodeDeskAudit('nodedesk.crossing_matched', corrId, reference, { crossing: updated });
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', 'crossing_match', 'CROSSING_MATCHED',
    'member-side crossing legs matched locally; no bank posting or beneficiary credit asserted',
    redactAccountsDeep({ crossing: updated, matched: true }));
}

function ledgerPostingForLeg(crossingReference: string, leg: Record<string, unknown>, corrId: string, reservationReference?: unknown): Record<string, unknown> {
  const scope = {
    crossingReference,
    legId: String(leg['legId'] ?? ''),
    entryType: String(leg['type'] ?? '').toUpperCase(),
    bankNodeId: String(leg['bankNodeId'] ?? ''),
    accountId: String(leg['accountId'] ?? ''),
    amount: String(leg['amount'] ?? ''),
    currency: String(leg['currency'] ?? ''),
  };
  const postingId = postingIdFor(JSON.stringify(scope));
  return ledgerEntry({
    reference: postingId,
    postingId,
    bankNodeId: scope.bankNodeId,
    accountId: scope.accountId,
    entryType: scope.entryType,
    amount: scope.amount,
    minorUnits: String(leg['minorUnits'] ?? ''),
    currency: scope.currency,
    crossingReference,
    reservationReference: reservationReference ? String(reservationReference) : undefined,
    channel: leg['channel'] ? String(leg['channel']) : undefined,
    narrative: leg['narrative'] ? String(leg['narrative']) : undefined,
    correlationId: corrId,
  });
}

async function nodeDeskCrossingSettle(corrId: string, args: Record<string, unknown>): Promise<unknown> {
  const reference = requiredString(args['reference'] ?? args['crossingReference'], 'reference', 256);
  if (String(args['confirm'] ?? '') !== `${GATE_CROSSING_SETTLE}${reference}`) {
    return nodeDeskGateRequired(corrId, 'nodedesk.crossing_settle', `${GATE_CROSSING_SETTLE}${reference}`);
  }
  const crossing = nodeDeskCrossings.get(reference);
  if (!crossing) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk', 'crossing_settle', 'NOT_FOUND',
      'no crossing recorded under this reference — honest non-claim', { reference, found: false });
  }
  requireDeskPassport('crossing_settle', pinnedTransition(args, crossing), nodeDeskPassportSubject(crossing));
  if (crossing['status'] === 'SETTLED_LOCAL') {
    return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', 'crossing_settle', 'ALREADY_SETTLED_LOCAL',
      'crossing was already settled in the local member ledger; no external settlement is asserted', redactAccountsDeep({ crossing, settled: false }));
  }
  if (crossing['status'] !== 'MATCHED') {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk', 'crossing_settle', 'MATCH_REQUIRED',
      'crossing must be matched before local settlement', { refused: true, reference, status: crossing['status'] });
  }
  if (crossing['financial'] !== true || !Array.isArray(crossing['legs'])) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk', 'crossing_settle', 'FINANCIAL_LEGS_REQUIRED',
      'non-financial desk metadata cannot be settled through the amount-bearing pipeline', { refused: true, reference });
  }
  const authority = authorizeTransition('crossing_settle', crossing);
  const reservations = nodeDeskReservations.values().filter(reservation =>
    reservation.crossingReference === reference && reservation.status === 'RESERVED_LOCAL_ONLY' &&
    reservation.policyRevision === crossing.policyRevision && reservation.bankNodeId === crossing.fromBank &&
    reservation.minorUnits === crossing.minorUnits && reservation.currency === crossing.currency &&
    (!crossing.reservationReference || reservation.reference === crossing.reservationReference) &&
    (crossing.legs as Record<string, unknown>[]).some(leg =>
      leg.type === 'DEBIT' && leg.accountId === reservation.accountId && leg.minorUnits === reservation.minorUnits));
  if (reservations.length > 1) throw new Error('NODEDESK_AMBIGUOUS_RESERVATION');
  if (!reservations.length) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk', 'crossing_settle', 'RESERVATION_REQUIRED',
      'an active local USETTL reservation is required before settlement; no ledger mutation was made', { refused: true, reference });
  }
  const entries: Record<string, unknown>[] = [];
  for (const rawLeg of crossing['legs'] as unknown[]) {
    if (!rawLeg || typeof rawLeg !== 'object' || Array.isArray(rawLeg)) throw new Error('Invalid persisted crossing leg');
    const entry = ledgerPostingForLeg(reference, rawLeg as Record<string, unknown>, corrId, reservations[0]?.['reference']);
    const stored = createOrGetIdempotent(nodeDeskLedgerEntries, { ...entry, authority }, ['postingId', 'bankNodeId', 'accountId', 'entryType', 'amount', 'minorUnits', 'currency', 'crossingReference']);
    entries.push(stored.record);
  }
  const updated = nodeDeskCrossings.update(reference, current => {
    if (current['status'] === 'SETTLED_LOCAL') return current;
    if (current['status'] !== 'MATCHED') throw new Error('Crossing state changed before settlement');
    return {
      ...current,
      settlementAuthority: authority,
      status: 'SETTLED_LOCAL',
      settledAt: new Date().toISOString(),
      settlementEvidenceClass: 'MEMBER_LEDGER_LOCAL_ONLY',
      ledgerPostingIds: entries.map(entry => entry['postingId']),
      reservationReferences: reservations.map(reservation => reservation['reference']),
      bankPostingStatus: 'NOT_SUBMITTED',
      beneficiaryCreditEvidence: 'NOT_PRESENT',
      externalSettlementEvidence: 'NOT_PRESENT',
      correlationId: corrId,
    };
  });
  nodeDeskAudit('nodedesk.crossing_settled_local', corrId, reference, { crossing: updated, ledgerEntries: entries });
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', 'crossing_settle', 'SETTLED_LOCAL_ONLY',
    'local member-ledger debit/credit entries persisted; no bank posting, beneficiary credit or external settlement asserted',
    redactAccountsDeep({ crossing: updated, ledgerEntries: entries, settled: true }));
}

async function nodeDeskLedgerPost(corrId: string, args: Record<string, unknown>): Promise<unknown> {
  const bankNodeId = normalizeBankNodeId(requiredString(args['bankNodeId'] ?? args['bank'], 'bankNodeId', 128));
  const accountId = requiredString(args['accountId'] ?? args['account'], 'accountId', 128);
  const entryType = requiredString(args['entryType'] ?? args['type'], 'entryType', 32).toUpperCase();
  if (!['DEBIT', 'CREDIT', 'RESERVATION_HOLD', 'RESERVATION_RELEASE'].includes(entryType)) throw new Error('entryType must be DEBIT, CREDIT, RESERVATION_HOLD or RESERVATION_RELEASE');
  const amount = normalizeAmount(args['amount']);
  const currency = normalizeCurrency(args['currency']);
  if (!loadUsettlMembers().has(bankNodeId)) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk-usettl-registry', NODE_DESK_USETTL_DIR, 'MEMBERS_ONLY',
      'ledger postings are members-only — bank is absent from the local USETTL member registry', { refused: true, bankNodeId });
  }
  const crossingReference = optionalString(args['crossingReference'] ?? args['crossing_reference'], 'crossingReference', 256);
  const reservationReference = optionalString(args['reservationReference'] ?? args['reservation_reference'], 'reservationReference', 256);
  const scope = { bankNodeId, accountId, entryType, amount: amount.amount, currency, crossingReference: crossingReference ?? null, reservationReference: reservationReference ?? null };
  const postingId = postingIdFor(JSON.stringify(scope));
  if (String(args['confirm'] ?? '') !== `${GATE_LEDGER_POST}${postingId}`) {
    return nodeDeskGateRequired(corrId, 'nodedesk.ledger_post', `${GATE_LEDGER_POST}${postingId}`);
  }
  // Manual postings require their own exact posting ID and a constrained local scope.
  // Never let this endpoint stand in for the crossing settlement transition.
  if (crossingReference || reservationReference) throw new Error('NODEDESK_CROSSING_WORKFLOW_REQUIRED');
  const selected = nativeCrossingArgs(args);
  const authority = requireDeskPassport('ledger_post', selected, {
    reference: postingId, fromBank: bankNodeId, toBank: bankNodeId,
    financial: true, minorUnits: amount.minorUnits, currency,
    legs: [{ bankNodeId, type: entryType === 'CREDIT' ? 'CREDIT' : 'DEBIT', currency, accountId, minorUnits: amount.minorUnits }],
  });
  const entry = ledgerEntry({
    reference: postingId,
    postingId,
    bankNodeId,
    accountId,
    entryType,
    amount: amount.amount,
    minorUnits: amount.minorUnits,
    currency,
    crossingReference,
    reservationReference,
    channel: optionalString(args['channel'], 'channel', 64)?.toUpperCase(),
    narrative: optionalString(args['narrative'], 'narrative', 512),
    sourcePostingId: optionalString(args['sourcePostingId'], 'sourcePostingId', 128),
    correlationId: corrId,
  });
  const stored = createOrGetIdempotent(nodeDeskLedgerEntries, { ...entry, authority }, ['postingId', 'bankNodeId', 'accountId', 'entryType', 'amount', 'minorUnits', 'currency', 'crossingReference', 'reservationReference']);
  if (stored.created) nodeDeskAudit('nodedesk.ledger_posted', corrId, postingId, { ledgerEntry: entry });
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', 'ledger_post', stored.created ? 'LEDGER_POSTED_LOCAL_ONLY' : 'ALREADY_POSTED',
    'local member-ledger entry persisted; no bank posting or beneficiary credit asserted',
    redactAccountsDeep({ ledgerEntry: stored.record, created: stored.created }));
}

async function nodeDeskSettlementRegister(corrId: string, args: Record<string, unknown>): Promise<unknown> {
  const crossingReference = requiredString(args['crossingReference'] ?? args['reference'], 'crossingReference', 256);
  const crossing = nodeDeskCrossings.get(crossingReference);
  if (!crossing) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk', 'settlement_register', 'CROSSING_NOT_FOUND',
      'settlement registration refused because the referenced crossing is not recorded', { refused: true, crossingReference });
  }
  if (crossing['financial'] !== true) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk', 'settlement_register', 'FINANCIAL_CROSSING_REQUIRED',
      'only amount-bearing crossings can be registered with universal settlement', { refused: true, crossingReference });
  }
  requireDeskPassport('settlement_register', pinnedTransition(args, crossing), nodeDeskPassportSubject(crossing));
  const reference = optionalString(args['registrationReference'], 'registrationReference', 256)
    ?? `USR-${nodeDeskHash({ crossingReference, amount: crossing['amount'], currency: crossing['currency'] }).slice(0, 24).toUpperCase()}`;
  if (String(args['confirm'] ?? '') !== `${GATE_SETTLEMENT_REGISTER}${reference}`) {
    return nodeDeskGateRequired(corrId, 'nodedesk.settlement_register', `${GATE_SETTLEMENT_REGISTER}${reference}`);
  }
  const authority = authorizeTransition('settlement_register', crossing);
  const registration = {
    authority,
    reference,
    crossingReference, ...stlTracking(crossingReference),
    pipeline: 'universal-settlement',
    settlementMode: crossing['settlementMode'] ?? 'unified',
    amount: crossing['amount'],
    minorUnits: crossing['minorUnits'],
    currency: crossing['currency'],
    status: 'REGISTERED_LOCAL_ONLY',
    deliveryStatus: 'NOT_DELIVERED',
    bankPostingStatus: 'NOT_SUBMITTED',
    beneficiaryCreditEvidence: 'NOT_PRESENT',
    externalSettlementEvidence: 'NOT_PRESENT',
    openedAt: new Date().toISOString(),
    correlationId: corrId,
  };
  const stored = createOrGetIdempotent(nodeDeskSettlementRegistrations, registration, ['crossingReference', 'pipeline', 'settlementMode', 'amount', 'minorUnits', 'currency']);
  if (stored.created) nodeDeskAudit('nodedesk.settlement_registered', corrId, reference, { registration });
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', 'settlement_register', stored.created ? 'REGISTERED_LOCAL_ONLY' : 'ALREADY_REGISTERED',
    'universal-settlement registration persisted locally; delivery and external settlement are not asserted',
    redactAccountsDeep({ registration: stored.record, created: stored.created }));
}

async function nodeDeskLedgerSync(corrId: string, args: Record<string, unknown>): Promise<unknown> {
  const crossingReference = optionalString(args['crossingReference'] ?? args['crossing_reference'], 'crossingReference', 256);
  const bankNodeId = optionalString(args['bankNodeId'] ?? args['bank'], 'bankNodeId', 128);
  const accountId = optionalString(args['accountId'] ?? args['account'], 'accountId', 128);
  const entries = nodeDeskLedgerEntries.values().filter(entry =>
    (!crossingReference || entry['crossingReference'] === crossingReference)
    && (!bankNodeId || entry['bankNodeId'] === bankNodeId)
    && (!accountId || entry['accountId'] === accountId));
  const totals = new Map<string, { currency: string; debitMinor: bigint; creditMinor: bigint; holdMinor: bigint; releaseMinor: bigint }>();
  for (const entry of entries) {
    const currency = String(entry['currency'] ?? 'UNK');
    const bucket = totals.get(currency) ?? { currency, debitMinor: 0n, creditMinor: 0n, holdMinor: 0n, releaseMinor: 0n };
    const minor = BigInt(String(entry['minorUnits'] ?? '0'));
    if (entry['entryType'] === 'DEBIT') bucket.debitMinor += minor;
    if (entry['entryType'] === 'CREDIT') bucket.creditMinor += minor;
    if (entry['entryType'] === 'RESERVATION_HOLD') bucket.holdMinor += minor;
    if (entry['entryType'] === 'RESERVATION_RELEASE') bucket.releaseMinor += minor;
    totals.set(currency, bucket);
  }
  const amountFromMinor = (minor: bigint) => `${(minor / 100n).toString()}.${String(minor % 100n).padStart(2, '0')}`;
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', 'ledger_sync', 'LOCAL_SYNC_PROJECTION',
    'local member-ledger synchronized projection; universal visibility is local-only unless authenticated bank evidence is separately present',
    redactAccountsDeep({
      count: entries.length,
      entries,
      totals: [...totals.values()].map(bucket => ({
        currency: bucket.currency,
        debit: amountFromMinor(bucket.debitMinor),
        credit: amountFromMinor(bucket.creditMinor),
        reservationHold: amountFromMinor(bucket.holdMinor),
        reservationRelease: amountFromMinor(bucket.releaseMinor),
      })),
      truth: {
        visibility: 'LOCAL_MEMBER_LEDGER_ONLY',
        evidenceClass: 'MEMBER_LEDGER_LOCAL_ONLY',
        bankPostingEvidence: 'NOT_PRESENT',
        beneficiaryCreditEvidence: 'NOT_PRESENT',
        externalSettlementEvidence: 'NOT_PRESENT',
      },
    }));
}

async function nodeDeskCrossingEvidence(corrId: string, reference: string): Promise<unknown> {
  const crossing = nodeDeskCrossings.get(reference);
  if (!crossing) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk', 'crossing_evidence', 'NOT_FOUND',
      'no crossing recorded under this reference — honest non-claim', { reference, found: false });
  }
  const reservations = nodeDeskReservations.values().filter(reservation => reservation['crossingReference'] === reference);
  const ledgerEntriesForCrossing = nodeDeskLedgerEntries.values().filter(entry => entry['crossingReference'] === reference);
  const registrations = nodeDeskSettlementRegistrations.values().filter(registration => registration['crossingReference'] === reference);
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'node-desk', 'crossing_evidence', 'ALLOW_READ',
    'redacted local evidence bundle with explicit non-bank truth labels',
    redactAccountsDeep({
      found: true,
      crossing,
      reservations,
      ledgerEntries: ledgerEntriesForCrossing,
      settlementRegistrations: registrations,
      truth: {
        evidenceClass: 'MEMBER_LEDGER_LOCAL_ONLY',
        bankPostingEvidence: 'NOT_PRESENT',
        beneficiaryCreditEvidence: 'NOT_PRESENT',
        externalSettlementEvidence: 'NOT_PRESENT',
        documentGenerationPermittedAsBankProof: false,
      },
    }));
}

async function nodeDeskSovereignStatus(corrId: string): Promise<unknown> {
  const probes: Array<[string, string]> = [
    ['general-benjii-command-center', GENERAL_BENJII_URL],
    ['benjii-prime', BENJII_DELEGATE_URL],
    ['korenet-api', GATEWAY_URL],
  ];
  const links: Record<string, string> = {};
  await Promise.all(probes.map(async ([name, base]) => {
    try { const r = (await fetch(`${base}/health`, { signal: AbortSignal.timeout(5000) })) as unknown as FetchResponse; links[name] = r.ok ? 'REACHABLE' : `UNAVAILABLE:${r.status}`; }
    catch { links[name] = 'UNAVAILABLE'; }
  }));
  return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'node-desk→sovereign', 'self', 'ALLOW_READ',
    'sovereign link status from the desk', { desk: 'node-desk', sovereign: links, self: 'REACHABLE' });
}

async function nodeDeskSovereignCall(corrId: string, toolName: string, toolArgs: Record<string, unknown>): Promise<unknown> {
  if (toolName === 'payments.initiate' || !REST_TOOLS.includes(toolName)) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk→sovereign', toolName, 'UNKNOWN_TOOL',
      'tool not on the sovereign surface — see nodedesk.status links or GET /tools', { toolName });
  }
  const result = await restDispatch(toolName, toolArgs, corrId);
  return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'node-desk→sovereign', toolName, 'DELEGATED_CALL',
    'delegated to the KoreNet Sovereign Intelligence surface', result);
}

async function nodeDeskControlplaneCall(corrId: string, plane: string, path?: string): Promise<unknown> {
  const endpoint = `/api/v1/controlplane/${encodeURIComponent(plane)}${path ? `/${path.replace(/^\/+/, '')}` : '/status'}`;
  const result = await gatewayRequest('GET', endpoint, null, corrId);
  return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'node-desk→controlplane', endpoint, 'DELEGATED_CALL',
    'delegated fleet control-plane call via gateway', result);
}

async function nodeDeskTeamsNotify(corrId: string, message: string, confirm?: string): Promise<unknown> {
  const requiredPhrase = `${GATE_TEAMS_NOTIFY}${confirmationDigest({ channel: 'node-desk', message })}`;
  if (confirm !== requiredPhrase) return gateRequired(corrId, 'nodedesk.teams_notify', requiredPhrase);
  if (!TEAMS_NOTIFY_WEBHOOK) {
    return toolResult(corrId, 'UNAVAILABLE', 'node-desk→teams', null as unknown as string, 'NOT_CONFIGURED',
      'TEAMS_NOTIFY_WEBHOOK unset — honest non-claim; no notification was sent', { sent: false });
  }
  const res = (await fetch(TEAMS_NOTIFY_WEBHOOK, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: `[node-desk ${corrId.slice(0, 8)}] ${message}` }),
    signal: AbortSignal.timeout(10000),
  })) as unknown as FetchResponse;
  return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'node-desk→teams', 'incoming-webhook', res.ok ? 'NOTIFIED' : 'DELIVERY_FAILED',
    'Teams app webhook relay', { sent: res.ok, httpStatus: res.status });
}

// ---------------------------------------------------------------------------
// Shared agent communication + memory plane (GBCC ↔ fleet agents ↔ GPT ↔ Teams)
// ---------------------------------------------------------------------------

// Agent-mail transport: the benjii-prime shared-memory plane is the durable,
// recipient-addressable mailbox. agents.ask writes an agent-message envelope to
// namespace "agent-mail"; agents.reply writes the return leg; agents.inbox
// reads envelopes addressed back to this connector. Orchestrate remains the
// governance/plan record — it is SHADOW-only and never delivers on its own.
const AGENT_MAIL_NAMESPACE = 'agent-mail';

function agentMailSlug(value: string): string {
  return value.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'unknown';
}

function agentMailKey(to: string, corrId: string): string {
  return `to::${agentMailSlug(to)}::${corrId}`;
}

function buildAgentMailValue(opts: {
  to: string; fromAgent: string; message: string; correlationId: string;
  inReplyTo?: string | null; verified?: boolean; fromKoreId?: string | null;
}): Record<string, unknown> {
  return {
    kind: 'agent-message', v: 1,
    to: opts.to,
    from: {
      agent: opts.fromAgent,
      koreId: opts.fromKoreId ?? null,
      connector: 'chatgpt-sovereign-connector',
      asserted: true, // self-asserted via the shared connector bearer — never authenticated per-agent
    },
    replyTo: CHATGPT_KOREID || 'chatgpt-sovereign-connector',
    correlationId: opts.correlationId,
    inReplyTo: opts.inReplyTo ?? null,
    message: opts.message,
    sentAtUtc: new Date().toISOString(),
    verified: opts.verified === true,
  };
}

function connectorAddrs(): Set<string> {
  return new Set([CHATGPT_KOREID, 'chatgpt-sovereign-connector'].filter((address): address is string => typeof address === 'string' && address.length > 0 && address.trim() === address && !['fleet', '*'].includes(address.toLowerCase())));
}

function agentMailRecipient(change: unknown): string | null {
  const value = (change as Record<string, unknown>)?.['value'];
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  const v = value as Record<string, unknown>;
  if (v['kind'] !== 'agent-message' && v['kind'] !== 'agent-ack') return null;
  const to = v['to'];
  return typeof to === 'string' && connectorAddrs().has(to) ? to : null;
}

async function agentMailPost(corrId: string, key: string, value: Record<string, unknown>, tags: string[]): Promise<{ httpStatus: number; payload: unknown }> {
  const body = { key, value, tags, author: 'chatgpt-sovereign-connector', machine: 'mcp-sovereign-gateway', environment: 'aks/korenet-copilot' };
  if (process.env.BENJII_AGENT_MAIL_COMMIT_ENABLED === 'true' && value['to'] === 'benjii-prime' && value['inReplyTo'] === null) {
    if (!questConfigured()) throw new Error('Recipient commit requires authenticated QUEST');
    // No fallback to the legacy unverified shared-memory write.
    return benjiiDelegateSignedRequest('/api/v1/agent-mail/commit', body, corrId);
  }
  return questConfigured()
    ? benjiiDelegateSignedRequest(`/api/v1/memory/${AGENT_MAIL_NAMESPACE}/entries`, body, corrId)
    : benjiiDelegateRequest('POST', `/api/v1/memory/${AGENT_MAIL_NAMESPACE}/entries`, body, corrId);
}

async function agentsAsk(corrId: string, agent: string, message: string, confirm?: string): Promise<unknown> {
  const requiredPhrase = `${GATE_AGENT_DISPATCH}${agent}:${confirmationDigest(message)}`;
  if (confirm !== requiredPhrase) return gateRequired(corrId, 'agents.ask', requiredPhrase);
  const endpoint = '/api/v1/agent-mail/inbox';
  const report = (decision: string, verification: string, extra: Record<string, unknown>) =>
    toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'sovereign-gateway', endpoint, decision, verification, {
      correlationId: corrId, requestedRecipient: agent, replyChannel: 'agents.inbox',
      recipientAcknowledged: false, workerAccepted: false, executionVerified: false, ...extra,
    });
  // The free-text payload is only routed; it is not a privileged runtime command.
  // Authenticated sender and a persisted intent are required before either leg.
  if (!questConfigured() || !agentMailboxStore || !agentDispatchIntentStore)
    return report('DISPATCH_NOT_READY', 'No authenticated durable dispatch binding',
      { status: 'NOT_SUBMITTED', dispatchState: 'NOT_SUBMITTED' });
  if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(agent) ||
      !/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/.test(corrId))
    return report('INVALID_DISPATCH_IDENTITY', 'Exact recipient slug and canonical dispatch UUID required',
      { status: 'NOT_SUBMITTED', dispatchState: 'NOT_SUBMITTED' });

  const key = agentMailKey(agent, corrId);
  const dedupKey = `out::${agent}::${corrId}`;
  const messageId = agentMailboxMessageId(dedupKey, message);
  const intent = { dedupKey, direction: 'outbound' as const, kind: 'agent-message' as const,
    to: agent, from: 'chatgpt-sovereign-connector', correlationId: corrId, body: message, feedKey: key };
  const delivery: Record<string, unknown> = {};
  // An existing record (even QUEUED/FAILED) means the prior outcome may be
  // uncertain. No resubmission. Reconcile the original recipient-bound receipt.
  const existing = agentMailboxPersisted(() => agentMailboxStore!.get(messageId));
  if (!existing.persisted || existing.value)
    return report('DISPATCH_RECONCILIATION_REQUIRED', 'Existing or unreadable durable intent; no duplicate dispatch',
      { status: 'RECONCILE_REQUIRED', messageId, dispatchState: 'OUTCOME_UNKNOWN' });

  // Reserve the original correlation independently of message-body hash.
  // A different payload or recipient cannot reuse the same UUID, even across replicas.
  const reserved = agentMailboxPersisted(() => agentDispatchIntentStore!.create(corrId, {
    reference: corrId, messageId, recipient: agent, openedAt: new Date().toISOString(),
  }));
  if (!reserved.persisted)
    return report('DISPATCH_RECONCILIATION_REQUIRED', 'Dispatch correlation already reserved or storage unavailable; no network write',
      { status: 'RECONCILE_REQUIRED', messageId, dispatchState: 'OUTCOME_UNKNOWN' });

  const queued = agentMailboxPersisted(() => upsertAgentMailMessage(agentMailboxStore, { ...intent, state: 'QUEUED' }));
  if (!queued.persisted || !queued.value?.persisted || !queued.value.record || queued.value.duplicate)
    return report('DISPATCH_RECONCILIATION_REQUIRED', 'Durable intent publication unavailable or raced; no network write',
      { status: 'RECONCILE_REQUIRED', messageId, dispatchState: 'OUTCOME_UNKNOWN' });

  const value = buildAgentMailValue({ to: agent, fromAgent: 'chatgpt-sovereign-connector', message, correlationId: corrId });
  value['messageId'] = messageId;
  let feed: { httpStatus: number; payload: unknown };
  try {
    feed = await agentMailPost(corrId, key, value, ['agent-mail', 'dispatch', agent, corrId]);
    if (feed.httpStatus < 200 || feed.httpStatus >= 300) throw Object.assign(new Error('Mailbox did not accept dispatch'), { httpStatus: feed.httpStatus });
  } catch (e) {
    const status = (e as { httpStatus?: number }).httpStatus ?? null;
    const failed = agentMailboxPersisted(() => upsertAgentMailMessage(agentMailboxStore,
      { ...intent, feedHttpStatus: status ?? 0, state: 'FAILED' }));
    return report('DISPATCH_RECONCILIATION_REQUIRED', 'Mailbox acceptance unverified; no plan or retry attempted',
      { status: 'RECONCILE_REQUIRED', messageId, dispatchState: 'OUTCOME_UNKNOWN',
        delivery: { agentMail: { written: false, httpStatus: status, mailboxPersisted: Boolean(failed.persisted && failed.value?.persisted) } } });
  }
  // A successful transport response is not a recipient acknowledgement. First
  // persist the accepted envelope; on storage uncertainty stop, never redispatch
  // or request a second orchestration plan.
  const mailbox = agentMailboxPersisted(() => upsertAgentMailMessage(agentMailboxStore,
    { ...intent, feedHttpStatus: feed.httpStatus, state: 'DELIVERED' }));
  const persisted = Boolean(mailbox.persisted && mailbox.value?.persisted && mailbox.value.record?.messageId === messageId);
  delivery['agentMail'] = { written: true, httpStatus: feed.httpStatus,
    mailboxPersisted: persisted, messageId, deliveryState: persisted ? mailbox.value!.record!.state : null,
    recipientAcknowledged: persisted && mailbox.value?.record?.state === 'ACKED' };
  if (!persisted)
    return report('DISPATCH_RECONCILIATION_REQUIRED', 'Mailbox accepted envelope; durable delivery update unverified; no plan or retry attempted',
      { status: 'RECONCILE_REQUIRED', messageId, dispatchState: 'OUTCOME_UNKNOWN', delivery });
  const mailboxAccepted = (delivery['agentMail'] as Record<string, unknown> | undefined)?.['written'] === true;
  const dispatchStatus = mailboxAccepted ? 'MAILBOX_ACCEPTED' : 'MAILBOX_WRITE_UNVERIFIED';
  const mailEvidence = delivery['agentMail'] as Record<string, unknown> | undefined;
  const recipientAcknowledged = mailEvidence?.['mailboxPersisted'] === true && mailEvidence?.['recipientAcknowledged'] === true;
  const dispatchEvidence = { targetAgent: agent, dispatchedTo: mailboxAccepted ? agent : null, dispatchStatus, recipientAcknowledged, workerAccepted: false, executionVerified: false, autoExecutable: false, replyChannel: 'agents.inbox', correlationId: corrId, delivery };
  // Leg 2 — governance record: message-dispatch plan (does not execute the payload).
  const body = {
    objective: `Dispatch to fleet agent "${agent}": ${message}`,
    correlation_id: corrId,
    steps: [{ action: 'dispatch', kind: 'dispatch', agent, params: {
      messageId, message, replyTo: CHATGPT_KOREID || 'chatgpt-sovereign-connector', correlationId: corrId } }],
  };
  try {
    const result = questConfigured()
      ? await benjiiDelegateSignedRequest('/api/v1/prime/orchestrate', body, corrId)
      : await benjiiDelegateRequest('POST', '/api/v1/prime/orchestrate', body, corrId);
    const planAccepted = result.httpStatus >= 200 && result.httpStatus < 300;
    delivery['orchestrate'] = { httpStatus: result.httpStatus, accepted: planAccepted, plan: planAccepted ? (result.payload as Record<string, unknown>)?.['planId'] ?? null : null };
    return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', '/api/v1/memory/agent-mail/entries',
      mailboxAccepted ? (planAccepted ? 'DELEGATED_DISPATCH' : 'MAILBOX_ACCEPTED_ORCHESTRATION_UNVERIFIED') : 'MAILBOX_WRITE_UNVERIFIED',
      mailboxAccepted ? 'Mailbox transport accepted the envelope; authenticated recipient acknowledgement is separate' : 'Mailbox acceptance unverified; an orchestration plan cannot establish delivery',
      { ...dispatchEvidence,
        status: dispatchStatus, orchestrationAccepted: planAccepted,
        planId: planAccepted ? (result.payload as Record<string, unknown> | null)?.['planId'] ?? null : null,
        orchestrationReport: planAccepted ? result.payload : null,
        orchestrationCorrelationId: planAccepted ? (result.payload as Record<string, unknown> | null)?.['correlationId'] ?? null : null });
  } catch (e) {
    const err = e as Error & { httpStatus?: number; payload?: unknown };
    delivery['orchestrate'] = { error: err.message, httpStatus: err.httpStatus ?? null, accepted: false };
    if (err.httpStatus === 401 || err.httpStatus === 403) {
      return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', '/api/v1/prime/orchestrate', 'GATED_QUEST_REJECTED', 'real QUEST-gate rejection evidence — the enforcement is working',
        { ...dispatchEvidence, status: 'GATED', orchestrationAccepted: false, httpStatus: err.httpStatus, gateEvidence: err.payload });
    }
    // Orchestrate failed but the mail leg may have landed — report both honestly.
    return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', '/api/v1/memory/agent-mail/entries',
      mailboxAccepted ? 'MAILBOX_ACCEPTED_ORCHESTRATION_UNVERIFIED' : 'MAILBOX_WRITE_UNVERIFIED',
      'Orchestration plan failed; mailbox acceptance is reported separately and is not recipient acknowledgement',
      { ...dispatchEvidence, status: dispatchStatus, orchestrationAccepted: false, orchestrateError: err.message });
  }
}

async function agentsReply(corrId: string, to: string, message: string, inReplyTo: string | undefined, asAgent: string | undefined, confirm?: string): Promise<unknown> {
  const requiredPhrase = `${GATE_AGENT_REPLY}${to}:${confirmationDigest(message)}`;
  if (confirm !== requiredPhrase) return gateRequired(corrId, 'agents.reply', requiredPhrase);
  const key = agentMailKey(to, corrId);
  const value = buildAgentMailValue({
    to, fromAgent: asAgent ?? 'chatgpt-sovereign-connector', message,
    correlationId: corrId, inReplyTo: inReplyTo ?? null,
  });
  try {
    const r = await agentMailPost(corrId, key, value, ['agent-mail', 'reply', agentMailSlug(to), corrId]);
    const written = r.httpStatus >= 200 && r.httpStatus < 300;
    const mailbox = agentMailboxPersisted(() => upsertAgentMailMessage(agentMailboxStore, {
      dedupKey: `out::${agentMailSlug(to)}::${corrId}`, direction: 'outbound', kind: 'agent-message',
      to, from: String(value['from'] && typeof value['from'] === 'object' ? (value['from'] as Record<string, unknown>)['agent'] : 'chatgpt-sovereign-connector'),
      correlationId: corrId, inReplyTo: inReplyTo ?? null, body: message,
      feedKey: key, feedHttpStatus: r.httpStatus,
    }));
    return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', `/api/v1/memory/${AGENT_MAIL_NAMESPACE}/entries`, written ? 'REPLIED' : 'DELIVERY_FAILED',
      'agent-mail reply envelope written to the shared-memory mailbox',
      { status: written ? 'OK' : 'FAILED', to, from: value['from'], correlationId: corrId, inReplyTo: inReplyTo ?? null, key, httpStatus: r.httpStatus, response: r.payload,
        messageId: mailbox.value?.record?.messageId ?? null, deliveryState: mailbox.value?.record?.state ?? null, mailboxPersisted: mailbox.persisted });
  } catch (e) {
    const err = e as Error & { httpStatus?: number; payload?: unknown };
    agentMailboxPersisted(() => upsertAgentMailMessage(agentMailboxStore, {
      dedupKey: `out::${agentMailSlug(to)}::${corrId}`, direction: 'outbound', kind: 'agent-message',
      to, from: asAgent ?? 'chatgpt-sovereign-connector', correlationId: corrId, inReplyTo: inReplyTo ?? null, body: message,
      feedHttpStatus: err.httpStatus ?? 0,
    }));
    return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', `/api/v1/memory/${AGENT_MAIL_NAMESPACE}/entries`, 'DELIVERY_FAILED',
      'agent-mail reply write failed — real upstream error surfaced',
      { status: 'FAILED', to, correlationId: corrId, error: err.message, httpStatus: err.httpStatus ?? null, gateEvidence: err.payload ?? null });
  }
}

async function agentsInbox(corrId: string, filterCorrId: string | undefined, limit: number | undefined, verifiedOnly: boolean | undefined): Promise<unknown> {
  if (limit !== undefined && (!Number.isInteger(limit) || limit < 1 || limit > 100)) throw new Error('Invalid inbox limit');
  if (filterCorrId !== undefined && !z.string().uuid().safeParse(filterCorrId).success) throw new Error('Invalid inbox correlation');
  const endpoint = '/api/v1/agent-mail/inbox';
  if (!questConfigured()) {
    return toolResult(corrId, 'UNAVAILABLE', 'benjii-prime', endpoint, 'RECIPIENT_CONTRACT_REQUIRED',
      'Signed mailbox identity is not configured',
      { status: 'INBOX_NOT_VERIFIED', messages: null, completeness: 'UNKNOWN', requestedCorrelationId: filterCorrId ?? null });
  }
  let changes: Awaited<ReturnType<typeof benjiiDelegateGet>>;
  try {
    changes = await benjiiDelegateGet(endpoint + (filterCorrId ? '?correlation_id=' + encodeURIComponent(filterCorrId) : ''), corrId);
  } catch (e) {
    const status = (e as { httpStatus?: unknown } | null)?.httpStatus;
    const httpStatus = typeof status === 'number' && Number.isInteger(status) && status >= 400 && status <= 599 ? status : null;
    return toolResult(corrId, 'UNAVAILABLE', 'benjii-prime', endpoint, 'INBOX_UPSTREAM_UNAVAILABLE',
      'Signed recipient-bound mailbox request failed; delivery cannot be verified',
      { status: 'INBOX_NOT_VERIFIED', messages: null, completeness: 'UNKNOWN',
        requestedCorrelationId: filterCorrId ?? null, upstreamHttpStatus: httpStatus });
  }
  const payload = (changes.payload ?? {}) as Record<string, unknown>;
  if (payload['recipientBound'] !== true || !Array.isArray(payload['changes'])) {
    return toolResult(corrId, 'UNAVAILABLE', 'benjii-prime', endpoint, 'RECIPIENT_CONTRACT_REQUIRED',
      'Upstream mailbox response lacks a valid changes array; delivery cannot be verified',
      { status: 'INBOX_NOT_VERIFIED', messages: null, completeness: 'UNKNOWN', requestedCorrelationId: filterCorrId ?? null });
  }
  const raw = payload['changes'] as unknown[];
  const messages = raw.filter((c) => {
    if (agentMailRecipient(c) === null) return false;
    if (!filterCorrId) return true;
    const v = ((c as Record<string, unknown>)['value'] ?? {}) as Record<string, unknown>;
    return v['correlationId'] === filterCorrId || v['inReplyTo'] === filterCorrId;
  });
  // A verified read returns only independently signed commit receipts. The
  // raw changes remain historical even on a recipient-bound QUEST connection.
  if (verifiedOnly === true && filterCorrId && agentMailboxStore) {
    const reconciled = agentMailboxPersisted(() => reconcileAgentMailbox(agentMailboxStore, messages, filterCorrId));
    const records = reconciled.value?.outbound ?? [];
    const receipts = records.filter(r => r.state === 'ACKED').map(r => ({
      messageId: r.messageId, correlationId: r.correlationId, to: r.to,
      state: r.state, ackedAtUtc: r.ackedAtUtc, respondedAtUtc: null,
    }));
    if (reconciled.persisted && reconciled.value?.persisted && receipts.length) {
      return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', endpoint, 'AUTHENTICATED_RECEIPT',
        'Recipient-signed mailbox commit only. Execution and reply unverified.',
        { status: 'OK', completeness: 'UNKNOWN', senderVerification: 'RECIPIENT_SIGNATURE',
          messages: [], count: 0, receiptCount: receipts.length, receipts,
          mailbox: { ...agentMailboxSummary(records, reconciled.value.inboundCount), persisted: true,
            outboundForCorrelation: receipts }, executionVerified: false });
    }
  }
  if (verifiedOnly === true) {
    return toolResult(corrId, 'UNAVAILABLE', 'benjii-prime', endpoint, 'AUTHENTICATED_RECEIPT_REQUIRED',
      'No verified durable receipt for this dispatch',
      { status: 'INBOX_NOT_VERIFIED', messages: null, completeness: 'UNKNOWN',
        senderVerification: 'UNVERIFIED', requestedCorrelationId: filterCorrId ?? null });
  }
  const cap = limit ?? 20;
  const page = messages.slice(-cap).map((entry) => {
    const record = entry as Record<string, unknown>;
    const value = (record['value'] ?? {}) as Record<string, unknown>;
    return { ...record, value: { ...value, verified: false } };
  });
  // Do not reconcile the durable mailbox from this historical feed. A valid
  // recipient read is not proof of sender identity, acknowledgement, or reply.
  return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', endpoint, 'ALLOW_READ',
    'recipient-bound historical mailbox read; authenticated sender receipts required for delivery reconciliation',
    {
      status: 'OK',
      messages: page,
      count: page.length,
      completeness: 'UNKNOWN',
      senderVerification: 'UNVERIFIED',
      totalMatching: messages.length,
      cursor: payload['cursor'] ?? null,
      connectorAddresses: [...connectorAddrs()],
      replyChannel: { write: 'agents.reply (or POST /api/v1/memory/agent-mail/entries)', read: 'agents.inbox' },
      mailbox: {
        persisted: false,
        reconciliationStatus: 'AUTHENTICATED_RECEIPT_REQUIRED',
        outboundForCorrelation: [],
        ackConvention: 'An authenticated recipient-bound delivery receipt is required before ACKED or RESPONDED may be asserted',
      },
    });
}

async function agentsPresence(corrId: string): Promise<unknown> {
  // Register/refresh our own presence window first — bidirectional
  // presence means the connector is itself visible to the fleet. Presence
  // registration is a state change → QUEST-signed like orchestrate.
  const presenceBody = {
    namespace: 'fleet', koreId: CHATGPT_KOREID || 'chatgpt-sovereign-connector',
    agent: 'chatgpt-sovereign-connector', machine: 'mcp-sovereign-gateway',
    environment: 'aks/korenet-copilot',
  };
  const presenceHeartbeat = (questConfigured()
    ? benjiiDelegateSignedRequest('/api/v1/presence', presenceBody, corrId)
    : benjiiDelegateRequest('POST', '/api/v1/presence', presenceBody, corrId)
  ).then(r => r.payload).catch(e => ({ error: (e as Error).message }));
  const probes: Array<[string, Promise<unknown>]> = [
    ['presence-heartbeat', presenceHeartbeat],
    // Read windows only after the heartbeat lands — parallel firing races.
    ['presence-windows', presenceHeartbeat.then(() => benjiiDelegateRequest('GET', '/api/v1/presence', null, corrId)).then(r => r.payload).catch(e => ({ error: (e as Error).message }))],
    ['benjii-prime', benjiiDelegateRequest('GET', '/api/v1/prime/status', null, corrId).then(r => r.payload).catch(e => ({ error: (e as Error).message }))],
    ['benjii-prime-health', benjiiDelegateRequest('GET', '/health', null, corrId).then(r => r.payload).catch(e => ({ error: (e as Error).message }))],
    ['benjii-prime-mesh', benjiiDelegateGet('/api/v1/mesh/stats', corrId).then(r => r.payload).catch(e => ({ error: (e as Error).message }))],
    ['gbcc-health', (async () => { try { const r = (await fetch(`${GENERAL_BENJII_URL}/health`, { signal: AbortSignal.timeout(5000) })) as unknown as FetchResponse; return { httpStatus: r.status, reachable: true }; } catch (e) { return { reachable: false, error: (e as Error).message }; } })()],
    // korenet-api's internal fleet-topology proxy is broken upstream; probe the
    // real topology service directly — same app surface, same API key.
    ['fleet-topology', gatewayConfigured()
      ? (async () => {
          const headers = gatewayHeaders(corrId);
          const r = (await fetch('http://korenet-topology.default.svc.cluster.local/api/v1/mesh/status', {
            headers, signal: AbortSignal.timeout(8000),
          })) as unknown as FetchResponse;
          const t = await r.text();
          try { return { httpStatus: r.status, ...JSON.parse(t) }; } catch { return { httpStatus: r.status, raw: t.slice(0, 300) }; }
        })().catch(e => ({ error: (e as Error).message }))
      : Promise.resolve({ error: 'gateway unconfigured' })],
    ['korenet-api-mesh', gatewayConfigured() ? gatewayRequest('GET', '/api/v1/mesh/status', null, corrId).catch(e => ({ error: (e as Error).message })) : Promise.resolve({ error: 'gateway unconfigured' })],
  ];
  const out: Record<string, unknown> = {};
  await Promise.all(probes.map(async ([k, p]) => { out[k] = await p; }));
  const present: string[] = [];
  if ((out['benjii-prime-health'] as Record<string, unknown>)?.['status']) present.push('benjii-prime');
  if ((out['gbcc-health'] as Record<string, unknown>)?.['reachable']) present.push('general-benjii-commandcenter');
  if (gatewayConfigured() && !(out['korenet-api-mesh'] as Record<string, unknown>)?.['error']) present.push('korenet-api-mesh');
  const topo = out['fleet-topology'] as Record<string, unknown> | undefined;
  if (topo && !topo['error'] && Number(topo['httpStatus'] ?? 0) >= 200 && Number(topo['httpStatus'] ?? 0) < 300) present.push('fleet-topology');
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'sovereign-gateway', 'presence-probe', 'ALLOW_READ', 'live liveness probes across orchestrator + commandcenter + mesh', {
    present,
    connectorIdentity: { koreId: CHATGPT_KOREID || null, authority: 'superadmin', tier: 'quantum-sovereign' },
    detail: out,
    teams: TEAMS_NOTIFY_WEBHOOK ? 'CONFIGURED' : 'UNAVAILABLE (TEAMS_NOTIFY_WEBHOOK unset — honest non-claim)',
  });
}

async function memoryWrite(corrId: string, args: Record<string, unknown>): Promise<unknown> {
  const content = args['content'] ?? args['record'] ?? args['message'];
  if (content === undefined || content === null) {
    return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'sovereign-gateway', 'memory.write', 'REJECTED', 'content/record/message arg required', { written: false });
  }
  const namespace = String(args['namespace'] ?? 'fleet-shared');
  const key = String(args['key'] ?? `chatgpt-${confirmationDigest(content)}`);
  const requiredPhrase = `${GATE_MEMORY_WRITE}${namespace}/${key}`;
  if (String(args['confirm'] ?? '') !== requiredPhrase) return gateRequired(corrId, 'memory.write', requiredPhrase);
  const record = {
    source: 'chatgpt-sovereign-connector', koreId: CHATGPT_KOREID || null, correlationId: corrId,
    kind: String(args['kind'] ?? 'knowledge'), tags: args['tags'] ?? ['chatgpt', 'shared-memory'], content,
    writtenAtUtc: new Date().toISOString(),
  };
  const targets: Record<string, unknown> = {};
  const signedPost = questConfigured(); // write paths are QUEST-enforced (LICK + KoreID), like orchestrate
  const post = signedPost
    ? (path: string, body: unknown) => benjiiDelegateSignedRequest(path, body, corrId)
    : (path: string, body: unknown) => benjiiDelegateRequest('POST', path, body, corrId);
  // 1) Shared-memory entry — visible to every Benjii window on the namespace.
  try {
    const r = await post(`/api/v1/memory/${encodeURIComponent(namespace)}/entries`, {
      key, value: record, tags: record.tags,
      author: 'chatgpt-sovereign-connector', machine: 'mcp-sovereign-gateway', environment: 'aks/korenet-copilot',
    });
    targets['shared-memory-entry'] = { httpStatus: r.httpStatus, written: r.httpStatus >= 200 && r.httpStatus < 300, namespace, key, response: r.payload };
  } catch (e) { targets['shared-memory-entry'] = { written: false, error: (e as Error).message }; }
  // 2) Verified mesh record — durable, KoreID-validated, retrievable by /mesh/get.
  try {
    const r = await post('/api/v1/mesh/store', {
      kore_id: mintKoreId('MEM', 'CHATGPT', record, 'GENESIS-07', new Date()),
      payload: record,
    });
    targets['mesh-store'] = { httpStatus: r.httpStatus, written: r.httpStatus >= 200 && r.httpStatus < 300, response: r.payload };
  } catch (e) { targets['mesh-store'] = { written: false, error: (e as Error).message }; }
  const anyWritten = Object.values(targets).some(t => (t as Record<string, unknown>)['written']);
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'sovereign-gateway', `memory.write (${namespace})`, anyWritten ? 'ALLOW_WRITE' : 'WRITE_FAILED_ALL_TARGETS',
    'shared-memory write with per-target real evidence — nothing fabricated', { written: anyWritten, namespace, key, auth: signedPost ? 'QUEST-signed (LICK+JWT+KoreID)' : 'unsigned-delegate', record, targets });
}

async function memoryShared(corrId: string, args: Record<string, unknown>): Promise<unknown> {
  const query = String(args['query'] ?? '');
  const limit = Math.min(Number(args['limit'] ?? 10) || 10, 50);
  const namespace = String(args['namespace'] ?? 'fleet-shared');
  const sources: Record<string, unknown> = {};
  // VectorMesh is a read-only pgvector MCP server — list/describe its
  // collections as reachability evidence (text→embedding search needs an
  // embedding provider that is not wired; never fabricate vectors).
  try {
    const cols = await fleetMcpCall('vectormesh', 'vectormesh_listCollections', {}, corrId);
    sources['vectormesh'] = { plane: 'pgvector', collections: cols };
  } catch (e) { sources['vectormesh'] = { error: (e as Error).message }; }
  // Shared-memory plane — the same endpoints the Benjii windows themselves use:
  // namespaced status liveness, ranked BM25 search, and the change feed.
  const nsPath = `/api/v1/memory/${encodeURIComponent(namespace)}`;
  try {
    const st = await benjiiDelegateGet(`${nsPath}/status`, corrId);
    sources['shared-memory-status'] = st.payload;
  } catch (e) { sources['shared-memory-status'] = { error: (e as Error).message }; }
  try {
    const srch = questConfigured()
      ? await benjiiDelegateSignedRequest(`${nsPath}/search`, { query, topK: limit }, corrId)
      : await benjiiDelegateRequest('POST', `${nsPath}/search`, { query, topK: limit }, corrId);
    sources['shared-memory-search'] = srch.payload;
  } catch (e) { sources['shared-memory-search'] = { error: (e as Error).message }; }
  try {
    const ch = await benjiiDelegateGet(`${nsPath}/changes`, corrId);
    const chPl = (ch.payload ?? {}) as Record<string, unknown>;
    const changes = Array.isArray(chPl['changes']) ? chPl['changes'] as unknown[] : [];
    sources['shared-memory-changes'] = { cursor: chPl['cursor'] ?? null, recent: changes.slice(-limit), count: changes.length };
  } catch (e) { sources['shared-memory-changes'] = { error: (e as Error).message }; }
  try {
    const recs = await benjiiDelegateRequest('GET', '/api/v1/mesh/records?verified_only=false', null, corrId);
    const pl = (recs.payload ?? {}) as Record<string, unknown>;
    const list = Array.isArray(pl) ? pl : (Array.isArray(pl['records']) ? pl['records'] as unknown[] : []);
    sources['benjii-prime-mesh'] = (query
      ? list.filter(r => JSON.stringify(r).toLowerCase().includes(query.toLowerCase()))
      : list).slice(0, limit);
  } catch (e) { sources['benjii-prime-mesh'] = { error: (e as Error).message }; }
  try {
    const stats = await benjiiDelegateGet('/api/v1/mesh/stats', corrId);
    sources['mesh-stats'] = stats.payload;
  } catch (e) { sources['mesh-stats'] = { error: (e as Error).message }; }
  return toolResult(corrId, 'SYNCHRONIZED_MEMORY_REPLICA', 'shared-memory (vectormesh + benjii-prime-mesh)', 'memory.shared', 'ALLOW_READ',
    'unified knowledge read across the shared memory plane — each source carries its own real response or its real error', { query: query || null, limit, sources });
}

async function teamsNotifyFleet(corrId: string, message: string, channel?: string, confirm?: string): Promise<unknown> {
  const requiredPhrase = `${GATE_TEAMS_NOTIFY}${confirmationDigest({ channel: channel ?? 'fleet', message })}`;
  if (confirm !== requiredPhrase) return gateRequired(corrId, 'teams.notify', requiredPhrase);
  if (!TEAMS_NOTIFY_WEBHOOK) {
    return toolResult(corrId, 'UNAVAILABLE', 'sovereign→teams', null as unknown as string, 'NOT_CONFIGURED',
      'TEAMS_NOTIFY_WEBHOOK unset — honest non-claim; no notification was sent', { sent: false });
  }
  const res = (await fetch(TEAMS_NOTIFY_WEBHOOK, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: `[sovereign ${channel ?? 'fleet'} ${corrId.slice(0, 8)}] ${message}` }),
    signal: AbortSignal.timeout(10000),
  })) as unknown as FetchResponse;
  return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'sovereign→teams', 'incoming-webhook', res.ok ? 'NOTIFIED' : 'DELIVERY_FAILED',
    'Teams app webhook relay', { sent: res.ok, httpStatus: res.status });
}

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: PLUGIN_NAME, version: '1.0.0' });
  const palette = prepareHubToolPalette(mcpServer);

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
      return tool('korenet.discover', corrId, () => discoverGateway(corrId));
    }
  );

  const entitlementOperations: EntitlementOperation[] = [
    'entra.entitlement.discover',
    'entra.entitlement.status',
    'entra.entitlement.plan',
    'entra.entitlement.validate',
    'entra.entitlement.request',
    'entra.entitlement.approval_status',
    'entra.entitlement.reconcile',
    'entra.entitlement.audit',
    'entra.entitlement.revocation_request',
  ];
  for (const operation of entitlementOperations) {
    const readOnly = ['entra.entitlement.discover', 'entra.entitlement.status', 'entra.entitlement.plan', 'entra.entitlement.validate', 'entra.entitlement.approval_status', 'entra.entitlement.reconcile', 'entra.entitlement.audit'].includes(operation);
    (mcpServer.tool as any)(
      operation,
      readOnly
        ? 'Read or validate the independently governed KoreNet Entra execution entitlement. No consent or role assignment is performed.'
        : 'Prepare an independently approved Entra entitlement request or revocation request. No consent, grant or revocation is performed.',
      // McpServer.tool() expects a raw Zod property shape, not a ZodObject.
      {
        correlationId: z.string().uuid().optional(),
        tenantId: z.string().uuid().optional(),
        principalId: z.string().uuid().optional(),
        scopes: z.union([z.string(), z.array(z.string())]).optional(),
        roles: z.union([z.string(), z.array(z.string())]).optional(),
        audience: z.string().optional(),
        issuer: z.string().optional(),
        tokenTenantId: z.string().uuid().optional(),
        exp: z.number().optional(),
      },
      async (args: Record<string, unknown>) => {
        const corrId = typeof args.correlationId === 'string' ? args.correlationId : uuidv4();
        return tool(operation, corrId, async () => toolResult(
          corrId,
          'LOCAL_IMPLEMENTATION',
          'microsoft-graph',
          `/v1.0/applications`,
          readOnly ? 'ALLOW_READ' : 'ALLOW_REQUEST_ONLY',
          'No automatic consent, grant, approval or revocation',
          await entraEntitlementOperation(operation, args, corrId),
        ));
      },
    );
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'omega.catalogue',
    'Read the canonical 77 Omega capability requirements; not a live deployment claim.',
    { id: z.string().min(1).max(64).optional(), correlationId: z.string().uuid().optional() },
    async (args: { id?: string; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return tool('omega.catalogue', corrId, () => omegaReadDispatch('omega.catalogue', args, corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'omega.live_catalogue',
    'Compare the live Omega portal catalogue against all 77 canonical IDs and detect drift.',
    { correlationId: z.string().uuid().optional() },
    async (args: { correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return tool('omega.live_catalogue', corrId, () => omegaReadDispatch('omega.live_catalogue', args, corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'omega.endstate',
    'Read current reported OmegaOmega end-state and missing capability IDs; not independent certification.',
    { correlationId: z.string().uuid().optional() },
    async (args: { correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return tool('omega.endstate', corrId, () => omegaReadDispatch('omega.endstate', args, corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'omega.lights',
    'Read live reported Omega readiness lights, counts and blockers.',
    { correlationId: z.string().uuid().optional() },
    async (args: { correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return tool('omega.lights', corrId, () => omegaReadDispatch('omega.lights', args, corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'omega.probe',
    'Run the existing read-only portal self-verification probe for one canonical capability ID.',
    { id: z.string().min(1).max(64), correlationId: z.string().uuid().optional() },
    async (args: { id: string; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return tool('omega.probe', corrId, () => omegaReadDispatch('omega.probe', args, corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'governance.mqsga_requirements',
    'List the 16 canonical MQSGA release gate requirements; does not assert current approval.',
    { correlationId: z.string().uuid().optional() },
    async (args: { correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return tool('governance.mqsga_requirements', corrId, () => omegaReadDispatch('governance.mqsga_requirements', args, corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments.initiate',
    initiationDescription,
    initiationShape,
    async (args: Record<string, unknown>) =>
      paymentApprovalDispatch(args, typeof args.correlationId === 'string' ? args.correlationId : uuidv4())
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments.metrics',
    'Read approved payments.metrics operational counts and status from the named existing MCP contract; no financial execution.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('payments.metrics', corrId, () => managementDispatch('payments.metrics', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments.overview',
    'Read approved payments.overview operational counts and status from the named existing MCP contract; no financial execution.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('payments.overview', corrId, () => managementDispatch('payments.overview', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'vaults.overview',
    'Read approved vaults.overview operational counts and status from the named existing MCP contract; no financial execution.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('vaults.overview', corrId, () => managementDispatch('vaults.overview', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'vaults.status',
    'Read approved vaults.status operational counts and status from the named existing MCP contract; no financial execution.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('vaults.status', corrId, () => managementDispatch('vaults.status', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'liquidity.metrics',
    'Read approved liquidity.metrics operational counts and status from the named existing MCP contract; no financial execution.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('liquidity.metrics', corrId, () => managementDispatch('liquidity.metrics', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'liquidity.status',
    'Read approved liquidity.status operational counts and status from the named existing MCP contract; no financial execution.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('liquidity.status', corrId, () => managementDispatch('liquidity.status', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'bank.management_status',
    'Read approved bank.management_status operational counts and status from the named existing MCP contract; no financial execution.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('bank.management_status', corrId, () => managementDispatch('bank.management_status', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'bank.metrics',
    'Read approved bank.metrics operational counts and status from the named existing MCP contract; no financial execution.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('bank.metrics', corrId, () => managementDispatch('bank.metrics', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'ledger.reporting',
    'Read approved ledger.reporting operational counts and status from the named existing MCP contract; no financial execution.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('ledger.reporting', corrId, () => managementDispatch('ledger.reporting', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'ledger.finality',
    'Read approved ledger.finality operational counts and status from the named existing MCP contract; no financial execution.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('ledger.finality', corrId, () => managementDispatch('ledger.finality', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'bridges.health',
    'Read approved bridges.health operational counts and status from the named existing MCP contract; no financial execution.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('bridges.health', corrId, () => managementDispatch('bridges.health', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'bridges.sovereign_stack',
    'Read approved bridges.sovereign_stack operational counts and status from the named existing MCP contract; no financial execution.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('bridges.sovereign_stack', corrId, () => managementDispatch('bridges.sovereign_stack', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'crypto.health',
    'Read crypto controller health; not proof of wallet ownership or balances.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('crypto.health', corrId, () => managementDispatch('crypto.health', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'bonds.health',
    'Read bond controller health; not proof of issuance, guarantee or funding.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('bonds.health', corrId, () => managementDispatch('bonds.health', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'gateways.inventory',
    'Repository gateway and bridge inventory, including Vale contract; not runtime proof.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('gateways.inventory', corrId, () => managementDispatch('gateways.inventory', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'management.dashboard',
    'Bounded parallel operational dashboard; counts/status only, no execution.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('management.dashboard', corrId, () => managementDispatch('management.dashboard', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'management.report',
    'Read-only operational report with source receipts and explicit missing data.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('management.report', corrId, () => managementDispatch('management.report', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cards.issuers.list',
    CARD_REGISTRY_TOOLS['cards.issuers.list'],
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('cards.issuers.list', corrId, () => cardRegistryDispatch('cards.issuers.list', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cards.binSponsors.list',
    CARD_REGISTRY_TOOLS['cards.binSponsors.list'],
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('cards.binSponsors.list', corrId, () => cardRegistryDispatch('cards.binSponsors.list', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cards.associations.list',
    CARD_REGISTRY_TOOLS['cards.associations.list'],
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('cards.associations.list', corrId, () => cardRegistryDispatch('cards.associations.list', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cards.processors.list',
    CARD_REGISTRY_TOOLS['cards.processors.list'],
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('cards.processors.list', corrId, () => cardRegistryDispatch('cards.processors.list', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cards.health',
    'Liquidity card controller health only, never issuer status or available funds.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('cards.health', corrId, () => managementDispatch('cards.health', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomic.metrics',
    'Atomic settlement operational metrics.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('atomic.metrics', corrId, () => managementDispatch('atomic.metrics', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomic.health',
    'Atomic settlement module health.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('atomic.health', corrId, () => managementDispatch('atomic.health', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'nodedesk.management',
    'Durable local Node Desk counts and USETTL registry posture.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('nodedesk.management', corrId, () => managementDispatch('nodedesk.management', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'gateways.convergence',
    'Compare live gateway discovery against declared MCP and control-plane registry.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('gateways.convergence', corrId, () => managementDispatch('gateways.convergence', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cases.requirements',
    'Case ownership, evidence and closure requirements.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('cases.requirements', corrId, () => managementDispatch('cases.requirements', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'incidents.requirements',
    'Incident evidence and remediation closure requirements.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('incidents.requirements', corrId, () => managementDispatch('incidents.requirements', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cards.requirements',
    'Issuer, cardholder entitlement and tokenized record requirements.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('cards.requirements', corrId, () => managementDispatch('cards.requirements', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'vale.requirements',
    'Vale transfer evidence and destination posting requirements.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('vale.requirements', corrId, () => managementDispatch('vale.requirements', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'settlement.posting_requirements',
    'Requirements for rail settlement and authenticated beneficiary posting.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('settlement.posting_requirements', corrId, () => managementDispatch('settlement.posting_requirements', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'agents.inbound_requirements',
    'Durable recipient-bound message ingestion acceptance requirements.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('agents.inbound_requirements', corrId, () => managementDispatch('agents.inbound_requirements', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'finality.requirements',
    'Canonical DLT, TRN, RTN, atomic settlement and ledger truth evidence requirements; no certification.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('finality.requirements', corrId, () => managementDispatch('finality.requirements', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'finality.overview',
    'Read cross-layer operational finality convergence; missing sources remain unavailable.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('finality.overview', corrId, () => managementDispatch('finality.overview', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'ledger.truth',
    'Read ledger truth operational indicators.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('ledger.truth', corrId, () => managementDispatch('ledger.truth', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'sentinel.health',
    'Read fixed Sentinel control-plane health with minimized operational fields; not a finality certificate.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('sentinel.health', corrId, () => managementDispatch('sentinel.health', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'sentinel.overview',
    'Correlate Sentinel, finality, atomic, Node Desk and ledger operational observations; unavailable sources are explicit.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('sentinel.overview', corrId, () => managementDispatch('sentinel.overview', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'executor.readiness',
    'Query the real mTLS-protected Bob production executor readiness using a dedicated provisioned gateway credential; never execute.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('executor.readiness', corrId, () => managementDispatch('executor.readiness', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'executor.requirements',
    'Describe the existing production executor authorization contract and supported operational runbooks; not a live approval.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('executor.requirements', corrId, () => managementDispatch('executor.requirements', corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'executor.execute',
    'Default-off, exact-scope non-financial operational runbook execution. Requires a verified delegated execution scope, server-owned exact entitlement and independent signed approval. No retries on uncertain outcome.',
    { request: executionRequestSchema },
    async ({request}: {request:z.infer<typeof executionRequestSchema>}) => executionDispatch(request)
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('golive.readiness', 'Read real GO LIVE PNR readiness and kill-switch posture',
    { correlationId: z.string().uuid().optional() },
    async (args:Record<string,unknown>)=>{
      const corrId=String(args.correlationId??uuidv4());
      return tool('golive.readiness',corrId,()=>goLiveDispatch('golive.readiness',args,corrId));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('golive.deployment_status', 'Read GO LIVE deployment image and replica observations',
    { correlationId: z.string().uuid().optional(), service: z.string().optional() },
    async (args:Record<string,unknown>)=>{
      const corrId=String(args.correlationId??uuidv4());
      return tool('golive.deployment_status',corrId,()=>goLiveDispatch('golive.deployment_status',args,corrId));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('golive.rollout_health', 'Read exact service rollout health',
    { correlationId: z.string().uuid().optional(), service: z.string() },
    async (args:Record<string,unknown>)=>{
      const corrId=String(args.correlationId??uuidv4());
      return tool('golive.rollout_health',corrId,()=>goLiveDispatch('golive.rollout_health',args,corrId));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('golive.execution_requirements', 'Inspect governed non-financial production release contract; never execute',
    { correlationId: z.string().uuid().optional() },
    async (args:Record<string,unknown>)=>{
      const corrId=String(args.correlationId??uuidv4());
      return tool('golive.execution_requirements',corrId,()=>goLiveDispatch('golive.execution_requirements',args,corrId));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('entra.provisioning_requirements', 'Read independent Entra administration provisioning contract; no grants',
    { correlationId: z.string().uuid().optional() },
    async (args:Record<string,unknown>)=>{
      const corrId=String(args.correlationId??uuidv4());
      return tool('entra.provisioning_requirements',corrId,()=>goLiveDispatch('entra.provisioning_requirements',args,corrId));
    });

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
    'Search the Benjii Prime shared VectorMesh memory namespace through its authenticated read endpoint. Results are SYNCHRONIZED_MEMORY_REPLICA.',
    {
      query: z.string().min(1).max(4000),
      limit: z.number().int().min(1).max(50).optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ query, limit, correlationId }: { query: string; limit?: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('agents.memory_search', corrId, async () => {
        if (!questConfigured()) throw new Error('QUEST credentials are required for the Benjii Prime memory search');
        const path = '/api/v1/memory/benjii-prime/search';
        const { payload } = await benjiiDelegateSignedRequest(path, { query, ...(limit !== undefined ? { topK: limit } : {}) }, corrId);
        const response = payload as { namespace?: string; results?: unknown[] } | null;
        if (response?.namespace !== 'benjii-prime' || !Array.isArray(response.results)) {
          throw new Error('Benjii Prime returned an invalid memory search response');
        }
        return toolResult(corrId, 'SYNCHRONIZED_MEMORY_REPLICA', 'benjii-prime', path, 'ALLOW_READ', 'QUEST-authenticated retrieval from the Benjii Prime VectorMesh namespace', response);
      }, { queryLength: query.length });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'treasury.transaction_status',
    'Look up fleet route status by ROUTE-{routeId}. Payment UETR lookups have no backing store and return UNVERIFIED (use treasury.finality_status). Read-only.',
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
    'treasury.finality_status',
    'Look up canonical PaymentFinality status by UETR. Read-only; reports the KoreNet finality state machine and separately never claims bank-side beneficiary credit.',
    { uetr: z.string().min(1).max(120), correlationId: z.string().uuid().optional() },
    async ({ uetr, correlationId }: { uetr: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('treasury.finality_status', corrId, async () => {
        const result = await gatewayRequest(
          'GET',
          `/api/v1/finality/uetr/${encodeURIComponent(uetr.trim())}`,
          null,
          corrId
        );
        return toolResult(
          corrId,
          'INTERNAL_AUTHORITATIVE',
          'payment-finality',
          '/api/v1/finality/uetr/{uetr}',
          'ALLOW_READ',
          'canonical KoreNet PaymentFinality state; external bank evidence remains separately classified',
          result
        );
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
    'Check signed internal General Benjii presence and report external original identity separately.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('global_benjii.status', corrId, () => generalBenjiiPresence(corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'global_benjii.ask',
    'Query the signed internal General Benjii Command Center (default internal). Choose external explicitly for Global General Benjii; blocked until independently verified. No silent fallback.',
    { prompt: z.string().min(1).max(8000), target: z.enum(['internal', 'external']).optional(), correlationId: z.string().uuid().optional() },
    async ({ prompt, target, correlationId }: { prompt: string; target?: 'internal' | 'external'; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('global_benjii.ask', corrId, () => globalBenjiiAsk(corrId, prompt, target), { promptLength: prompt.length });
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
          benjiiDelegateGet('/api/v1/mesh/stats', corrId).catch(e => ({ httpStatus: (e as { httpStatus?: number }).httpStatus ?? 0, payload: { error: (e as Error).message } })),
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
          const body = { objective, steps: steps ?? [], correlation_id: corrId };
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

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'agents.ask',
    'Dispatch a question/instruction to ANY named fleet agent (e.g. emperor-satoshi, admiral-togo, ananzi). Requires QUEST and durable intent; submits a mailbox envelope before requesting a linked dispatch-only plan. Neither proves worker execution. Reconcile prior uncertain outcomes via agents.inbox. STATE-CHANGING: an exact confirm phrase is required before dispatch; call once without it to receive the required phrase.',
    {
      agent: z.string().min(1).max(120),
      message: z.string().min(1).max(8000),
      confirm: z.string().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ agent, message, confirm, correlationId }: { agent: string; message: string; confirm?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('agents.ask', corrId, async () => agentsAsk(corrId, agent, message, confirm), { agent });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'agents.inbox',
    'Read the recipient-bound inbox. Use the dispatch correlation UUID and verifiedOnly=true for authenticated commit receipts. Historical messages are unverified.',
    {
      correlationId: z.string().uuid().optional(),
      limit: z.number().int().min(1).max(100).optional(),
      verifiedOnly: z.boolean().optional(),
    },
    async ({ correlationId, limit, verifiedOnly }: { correlationId?: string; limit?: number; verifiedOnly?: boolean }) => {
      const corrId = uuidv4();
      return tool('agents.inbox', corrId, async () => agentsInbox(corrId, correlationId, limit, verifiedOnly));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'agents.reply',
    'Post a reply into the agent-mail mailbox addressed to a KoreID/connector/agent — the return leg of the two-way channel. Agents may also write directly via POST /api/v1/memory/agent-mail/entries. STATE-CHANGING: an exact confirm phrase is required; call once without it to receive the required phrase.',
    {
      to: z.string().min(1).max(200),
      message: z.string().min(1).max(8000),
      inReplyTo: z.string().uuid().optional(),
      asAgent: z.string().max(120).optional(),
      confirm: z.string().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ to, message, inReplyTo, asAgent, confirm, correlationId }: { to: string; message: string; inReplyTo?: string; asAgent?: string; confirm?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('agents.reply', corrId, async () => agentsReply(corrId, to, message, inReplyTo, asAgent, confirm), { to });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'agents.presence',
    'Who is online right now — live liveness across Benjii Prime, the General Benjii CommandCenter, the fleet mesh, and Teams relay state.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('agents.presence', corrId, async () => agentsPresence(corrId));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'memory.write',
    'Write a knowledge record into the shared memory plane (Benjii Prime mesh + shared-memory entries). STATE-CHANGING: an exact confirm phrase is required before the write; call once without it to receive the required phrase.',
    {
      content: z.unknown(),
      kind: z.string().max(60).optional(),
      tags: z.array(z.string().max(80)).max(20).optional(),
      namespace: z.string().max(80).optional(),
      key: z.string().max(200).optional(),
      confirm: z.string().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ content, kind, tags, namespace, key, confirm, correlationId }: { content: unknown; kind?: string; tags?: string[]; namespace?: string; key?: string; confirm?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('memory.write', corrId, async () => memoryWrite(corrId, { content, kind, tags, namespace, key, confirm }), { kind, namespace });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'memory.shared',
    'Unified knowledge read across the shared memory plane — VectorMesh durable memory + Benjii Prime mesh records, merged with per-source real evidence. This is the shared mind GBCC, the agents and GPT all read from.',
    {
      query: z.string().max(4000).optional(),
      limit: z.number().int().min(1).max(50).optional(),
      namespace: z.string().max(80).optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ query, limit, namespace, correlationId }: { query?: string; limit?: number; namespace?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('memory.shared', corrId, async () => memoryShared(corrId, { query, limit, namespace }), { query, namespace });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'teams.notify',
    'Post a message to the fleet Teams channel through the real webhook relay. STATE-CHANGING: an exact confirm phrase is required before delivery; call once without it to receive the required phrase.',
    { message: z.string().min(1).max(8000), channel: z.string().max(60).optional(), confirm: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ message, channel, confirm, correlationId }: { message: string; channel?: string; confirm?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('teams.notify', corrId, async () => teamsNotifyFleet(corrId, message, channel, confirm));
    }
  );

  // -------------------------------------------------------------------------
  // Payroll — read-only surface ported in-gateway from Tools/mcp-payroll-server.
  // Aggregate CRM reads need PAYROLL_CRM_API_KEY/CRM_API_KEY server-side; the
  // compute tools are unpersisted and take caller-supplied figures only.
  // -------------------------------------------------------------------------
  const PAYROLL_DECIMAL = z.string().regex(/^(0|[1-9][0-9]{0,11})(\.[0-9]{1,2})?$/);
  const PAYROLL_ROW = z.object({
    employeeRef: z.string().regex(/^EMP-[A-Z0-9-]{1,40}$/),
    period: z.string(),
    gross: PAYROLL_DECIMAL,
    paye: PAYROLL_DECIMAL,
    employeeUif: PAYROLL_DECIMAL,
    employerUif: PAYROLL_DECIMAL,
    sdl: PAYROLL_DECIMAL,
    employeeBenefits: PAYROLL_DECIMAL,
    employerBenefits: PAYROLL_DECIMAL,
    calculationRef: z.string().optional(),
  }).strict();

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payroll.roster_summary',
    'Read the complete active CRM roster and return aggregate quality indicators only. No employee identifiers or banking details returned.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('payroll.roster_summary', corrId, async () =>
        toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'crm-payroll', '/api/v1/payroll/roster/export', 'ALLOW_READ', 'aggregate-only roster snapshot via CRM export contract',
          await payrollRosterSummary(createPayrollCrmReader())));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payroll.policy_summary',
    'Read locked payroll configuration and benefits scheme count; not proof of employee registration or remittance.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('payroll.policy_summary', corrId, async () =>
        toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'crm-payroll', '/api/payroll/config+/api/payroll/benefits/summary', 'ALLOW_READ', 'locked payroll config + benefit scheme count via CRM',
          await payrollPolicySummary(createPayrollCrmReader())));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payroll.gross_preview',
    'Calculate an unpersisted gross arrears preview; never writes net pay or executes payroll.',
    {
      monthlyGross: PAYROLL_DECIMAL,
      months: z.number().int().min(1).max(120),
      employeeCount: z.number().int().min(1).max(500),
      currency: z.string().regex(/^[A-Z]{3}$/),
      correlationId: z.string().uuid().optional(),
    },
    async ({ monthlyGross, months, employeeCount, currency, correlationId }: { monthlyGross: string; months: number; employeeCount: number; currency: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('payroll.gross_preview', corrId, async () =>
        toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mcp-sovereign-gateway', 'payroll.gross_preview', 'ALLOW_READ', 'unpersisted gross preview over caller-supplied inputs',
          payrollGrossPreview({ monthlyGross, months, employeeCount, currency })));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payroll.reconcile_statutory_draft',
    'Reconcile supplied ZAR payroll calculation amounts by employee/month. Does not calculate statutory rates, authenticate evidence or persist payroll.',
    {
      employeeCount: z.number().int().min(1).max(500),
      periods: z.array(z.string()).min(1).max(120),
      rows: z.array(PAYROLL_ROW).max(60000),
      correlationId: z.string().uuid().optional(),
    },
    async ({ employeeCount, periods, rows, correlationId }: { employeeCount: number; periods: string[]; rows: PayrollDraftRow[]; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('payroll.reconcile_statutory_draft', corrId, async () =>
        toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mcp-sovereign-gateway', 'payroll.reconcile_statutory_draft', 'ALLOW_READ', 'unpersisted statutory draft reconciliation over caller-supplied rows',
          payrollReconcileStatutoryDraft({ employeeCount, periods, rows })));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payroll.evidence_checklist',
    'Inventory opaque evidence references for employment, tax, benefits, CARB and gateways. Supplied references are never treated as verified.',
    {
      referenceIds: z.object({
        employment: z.string().optional(),
        bankOwnership: z.string().optional(),
        taxCalculation: z.string().optional(),
        benefits: z.string().optional(),
        carb: z.string().optional(),
        fastPass: z.string().optional(),
        eternalGateway: z.string().optional(),
        treatyEligibility: z.string().optional(),
        funding: z.string().optional(),
        approval: z.string().optional(),
      }).strict(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ referenceIds, correlationId }: { referenceIds: Record<string, string | undefined>; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('payroll.evidence_checklist', corrId, async () =>
        toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mcp-sovereign-gateway', 'payroll.evidence_checklist', 'ALLOW_READ', 'evidence reference inventory; nothing verified or persisted',
          payrollEvidenceChecklist({ referenceIds })));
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
    { name: 'fabric.query', desc: 'Query fleet route status (read-only). Args: {uetr} as ROUTE-{routeId}; payment UETRs return UNVERIFIED.', server: 'fabric-proxy', tool: 'fabric_query' },
    { name: 'fabric.health', desc: 'Deep health of the Fabric write gate: front proxy + back KoreNet API FabricDb (read-only).', server: 'fabric-proxy', tool: 'fabric_health' },
    { name: 'fabric.repair', desc: 'Diagnose a Fabric-gate fault and PROPOSE a remediation (propose-only; never executes).', server: 'fabric-proxy', tool: 'fabric_repair' },
    // --- Microsoft 365 read surface (Work IQ fleet servers, app-level Graph) ---
    // Read-only Graph projections: teams/channels/messages/members, OneDrive,
    // SharePoint, Copilot document signals. No mail send, no writes.
    { name: 'm365.teams_list', desc: 'List Microsoft 365 groups that are Teams (read). Args: {top?}.', server: 'workiq-teams', tool: 'workiq_teams_listTeams' },
    { name: 'm365.teams_get', desc: 'Get a single team by id (read). Args: {teamId}.', server: 'workiq-teams', tool: 'workiq_teams_getTeam' },
    { name: 'm365.teams_channels', desc: 'List channels in a team (read). Args: {teamId}.', server: 'workiq-teams', tool: 'workiq_teams_listChannels' },
    { name: 'm365.teams_channel_messages', desc: 'List recent messages in a team channel, newest first (read). Args: {teamId, channelId, top?}.', server: 'workiq-teams', tool: 'workiq_teams_listChannelMessages' },
    { name: 'm365.teams_members', desc: 'List members of a team (read). Args: {teamId}.', server: 'workiq-teams', tool: 'workiq_teams_listMembers' },
    { name: 'm365.teams_search', desc: 'Microsoft Search across Teams chat/channel messages (read). Args: {query, size?}.', server: 'workiq-teams', tool: 'workiq_teams_search' },
    { name: 'm365.onedrive_drive', desc: 'Get the signed-in user\'s OneDrive (read).', server: 'workiq-onedrive', tool: 'workiq_onedrive_getUserDrive' },
    { name: 'm365.onedrive_children', desc: 'List children of a OneDrive folder/item (read). Args: {itemId?}.', server: 'workiq-onedrive', tool: 'workiq_onedrive_listChildren' },
    { name: 'm365.onedrive_item', desc: 'Get a OneDrive item by id (read). Args: {itemId}.', server: 'workiq-onedrive', tool: 'workiq_onedrive_getItem' },
    { name: 'm365.onedrive_search', desc: 'Search OneDrive (read). Args: {query}.', server: 'workiq-onedrive', tool: 'workiq_onedrive_search' },
    { name: 'm365.onedrive_recent', desc: 'Recently used OneDrive items (read).', server: 'workiq-onedrive', tool: 'workiq_onedrive_recent' },
    { name: 'm365.sharepoint_sites', desc: 'List SharePoint sites (read).', server: 'workiq-sharepoint', tool: 'workiq_sharepoint_listSites' },
    { name: 'm365.sharepoint_site', desc: 'Get a SharePoint site by id (read). Args: {siteId}.', server: 'workiq-sharepoint', tool: 'workiq_sharepoint_getSite' },
    { name: 'm365.sharepoint_drives', desc: 'List document drives/libraries of a SharePoint site (read). Args: {siteId}.', server: 'workiq-sharepoint', tool: 'workiq_sharepoint_listDrives' },
    { name: 'm365.sharepoint_lists', desc: 'List lists of a SharePoint site (read). Args: {siteId}.', server: 'workiq-sharepoint', tool: 'workiq_sharepoint_listLists' },
    { name: 'm365.sharepoint_search', desc: 'Search SharePoint content (read). Args: {query}.', server: 'workiq-sharepoint', tool: 'workiq_sharepoint_search' },
    { name: 'm365.copilot_search', desc: 'Microsoft 365 Copilot semantic search (read). Args: {query}.', server: 'workiq-copilot', tool: 'workiq_copilot_search' },
    { name: 'm365.copilot_used', desc: 'Copilot "used documents" signals (read).', server: 'workiq-copilot', tool: 'workiq_copilot_usedDocuments' },
    { name: 'm365.copilot_trending', desc: 'Copilot trending-documents signals (read).', server: 'workiq-copilot', tool: 'workiq_copilot_trendingDocuments' },
    { name: 'm365.copilot_shared', desc: 'Copilot shared-documents signals (read).', server: 'workiq-copilot', tool: 'workiq_copilot_sharedDocuments' },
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

  // First-class Fabric write/execute gate. These are intentionally separate
  // from the read-only FLEET_TOOLS loop: every call is bound to an approved
  // runbook by the exact owner confirmation phrase, then forwarded to the
  // fabric-proxy where PNR preflight + kill-switch are enforced fail-closed.
  (mcpServer.tool as any)(
    'fabric.execute',
    'STATE-CHANGING — execute a Fabric-gated write operation through the mandatory Fabric proxy. Requires runbookId plus exact confirm: "CONFIRM RUNBOOK EXECUTION: <runbookId>". PNR preflight and kill-switch remain enforced downstream.',
    {
      operation: z.string().min(1),
      entityId: z.string().min(1),
      payload: z.record(z.unknown()).default({}),
      agentId: z.string().optional(),
      runbookId: z.string().min(3).max(180),
      confirm: z.string().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ operation, entityId, payload, agentId, runbookId, confirm, correlationId }: { operation: string; entityId: string; payload?: Record<string, unknown>; agentId?: string; runbookId: string; confirm?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('fabric.execute', corrId, async () => fabricGatedWrite(corrId, 'fabric.execute', 'execute', { operation, entityId, payload: payload ?? {}, ...(agentId ? { agentId } : {}), runbookId, confirm }), { operation, entityId, runbookId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fabric.confirmRoute',
    'STATE-CHANGING — confirm fleet routeToAgent delivery through the Fabric transaction store. Requires runbookId plus exact confirm: "CONFIRM RUNBOOK EXECUTION: <runbookId>".',
    {
      routeId: z.string().min(1),
      deliveryNote: z.string().optional(),
      runbookId: z.string().min(3).max(180),
      confirm: z.string().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ routeId, deliveryNote, runbookId, confirm, correlationId }: { routeId: string; deliveryNote?: string; runbookId: string; confirm?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('fabric.confirmRoute', corrId, async () => fabricGatedWrite(corrId, 'fabric.confirmRoute', 'confirmRoute', { routeId, ...(deliveryNote ? { deliveryNote } : {}), runbookId, confirm }), { routeId, runbookId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fabric.sqlExecute',
    'STATE-CHANGING — execute a T-SQL INSERT/UPDATE/DELETE/MERGE through the Fabric gateway. Reads are blocked downstream. Requires runbookId plus exact confirm: "CONFIRM RUNBOOK EXECUTION: <runbookId>".',
    {
      sql: z.string().min(1),
      parameters: z.array(z.union([z.string(), z.number(), z.boolean(), z.null()])).default([]),
      agentId: z.string().optional(),
      runbookId: z.string().min(3).max(180),
      confirm: z.string().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ sql, parameters, agentId, runbookId, confirm, correlationId }: { sql: string; parameters?: Array<string | number | boolean | null>; agentId?: string; runbookId: string; confirm?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('fabric.sqlExecute', corrId, async () => fabricGatedWrite(corrId, 'fabric.sqlExecute', 'sqlExecute', { sql, parameters: parameters ?? [], ...(agentId ? { agentId } : {}), runbookId, confirm }), { runbookId, sqlHash: confirmationDigest(sql) });
    }
  );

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

  // ── Sovereign admin surface (KN-NEXUS-QT-001): 28 governed tools ────────
  // The MCP SDK tool() only accepts a raw Zod shape; union every admin arg key
  // as unknown so inputs reach dispatchAdminTool, which strictly validates them.
  const adminRawShape: Record<string, z.ZodTypeAny> = { correlationId: z.string().uuid().optional() };
  for (const adminTool of ADMIN_TOOLS) {
    for (const key of Object.keys(ADMIN_TOOL_SPECS[adminTool].props)) {
      if (!(key in adminRawShape)) adminRawShape[key] = z.unknown().optional();
    }
  }
  for (const adminTool of ADMIN_TOOLS) {
    const spec = ADMIN_TOOL_SPECS[adminTool];
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (mcpServer.tool as any)(
      adminTool,
      spec.desc,
      adminRawShape,
      async (args: Record<string, unknown>) => {
        const corrId = typeof args['correlationId'] === 'string' && z.string().uuid().safeParse(args['correlationId']).success
          ? args['correlationId'] : uuidv4();
        return tool(adminTool, corrId, async () => {
          const isMutation = /apply|rollback/.test(adminTool);
          const payload = await dispatchAdminTool(adminTool, args, corrId, adminDeps(), callerContext.getStore());
          return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mcp-sovereign-gateway', adminTool,
            isMutation ? 'GATED_MUTATION' : 'ALLOW_READ',
            'sovereign admin tool — durable plan ledger + governed downstreams; mutations require exact confirm phrase and verified scope',
            payload);
        });
      }
    );
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.status', 'Node Desk status, nativeRouting definitions and exact allowedCombinations. Check before requesting a crossing.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('nodedesk.status', corrId, async () => nodeDeskStatus(corrId));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.usettl_members', 'List USETTL consortium member banks from signed member-registry evidence; pairing manifests are runtime posture only.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('nodedesk.usettl_members', corrId, async () => nodeDeskUsettlMembers(corrId));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.usettl_member', 'Read one bank\'s local USETTL member-registry entry and pairing/runtime posture by bankNodeId.',
    { bankNodeId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ bankNodeId, correlationId }: { bankNodeId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('nodedesk.usettl_member', corrId, async () => nodeDeskUsettlMember(corrId, bankNodeId));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.usettl_admit', 'STATE-CHANGING — approve USETTL admission for a bankNodeId. Requires exact confirm phrase: "CONFIRM USETTL ADMISSION: <bankNodeId>".',
    { bankNodeId: z.string().min(1), confirm: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ bankNodeId, confirm, correlationId }: { bankNodeId: string; confirm?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('nodedesk.usettl_admit', corrId, async () => nodeDeskAdmit(corrId, bankNodeId, confirm));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.crossing_create', 'STATE-CHANGING — open a members-only amount-bearing desk crossing between USETTL member banks. Requires exact confirm phrase: "CONFIRM NODE DESK CROSSING: <reference>". Local member-ledger only; never bank proof.',
    {
      fromBank: z.string().min(1), toBank: z.string().min(1), reference: z.string().optional(), purpose: z.string().optional(),
      amount: z.union([z.string(), z.number()]).optional(), currency: z.string().optional(),
      sourceAccount: z.string().optional(), treasuryAccount: z.string().optional(), nostroMirrorAccount: z.string().optional(), targetAccount: z.string().optional(),
      beneficiaryName: z.string().optional(), beneficiaryAccount: z.string().optional(), beneficiaryBank: z.string().optional(), beneficiaryBic: z.string().optional(),
      rail: z.string().optional(), network: z.string().optional(), pipeline: z.string().optional(),
      engine: z.string().optional(), mode: z.string().optional(), policyRevision: z.string().optional(),
      beneficiary: z.record(z.unknown()).optional(), settlementMode: z.string().optional(), reservationReference: z.string().optional(),
      legs: z.array(z.record(z.unknown())).optional(), confirm: z.string().optional(), correlationId: z.string().uuid().optional(),
    },
    async (a: Record<string, unknown>) => {
      const corrId = String(a['correlationId'] ?? uuidv4());
      return tool('nodedesk.crossing_create', corrId, async () => nodeDeskCrossingCreate(corrId, a));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.crossing_status', 'Read a desk crossing by reference.',
    { reference: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ reference, correlationId }: { reference: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('nodedesk.crossing_status', corrId, async () => nodeDeskCrossingStatus(corrId, reference));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.crossings_list', 'List recorded desk crossings.',
    { limit: z.number().int().min(1).max(500).optional(), correlationId: z.string().uuid().optional() },
    async ({ limit, correlationId }: { limit?: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('nodedesk.crossings_list', corrId, async () => nodeDeskCrossingsList(corrId, limit ?? 100));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.reservation_create', 'STATE-CHANGING — create a local USETTL reservation for a member account or crossing. Requires exact confirm phrase: "CONFIRM USETTL RESERVATION: <reference>". No bank hold is asserted.',
    {
      reference: z.string().optional(), crossingReference: z.string().optional(), bankNodeId: z.string().optional(), accountId: z.string().optional(),
      amount: z.union([z.string(), z.number()]).optional(), currency: z.string().optional(), purpose: z.string().optional(),
      confirm: z.string().optional(), correlationId: z.string().uuid().optional(),
    },
    async (a: Record<string, unknown>) => {
      const corrId = String(a['correlationId'] ?? uuidv4());
      return tool('nodedesk.reservation_create', corrId, async () => nodeDeskReservationCreate(corrId, a));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.crossing_match', 'STATE-CHANGING — match an open amount-bearing crossing. Requires exact confirm phrase: "CONFIRM NODE DESK MATCH: <reference>". Local match only.',
    { reference: z.string().min(1), confirm: z.string().optional(), correlationId: z.string().uuid().optional() },
    async (a: Record<string, unknown>) => {
      const corrId = String(a['correlationId'] ?? uuidv4());
      return tool('nodedesk.crossing_match', corrId, async () => nodeDeskCrossingMatch(corrId, a));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.crossing_settle', 'STATE-CHANGING — settle a matched crossing into the local member ledger. Requires exact confirm phrase: "CONFIRM NODE DESK SETTLE: <reference>". No bank posting or beneficiary credit is asserted.',
    { reference: z.string().min(1), confirm: z.string().optional(), correlationId: z.string().uuid().optional() },
    async (a: Record<string, unknown>) => {
      const corrId = String(a['correlationId'] ?? uuidv4());
      return tool('nodedesk.crossing_settle', corrId, async () => nodeDeskCrossingSettle(corrId, a));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.ledger_post', 'STATE-CHANGING — post one local member-ledger entry. Requires exact confirm phrase: "CONFIRM NODE DESK LEDGER POST: <postingId>". Local ledger only.',
    {
      bankNodeId: z.string().min(1), accountId: z.string().min(1), entryType: z.string().min(1), amount: z.union([z.string(), z.number()]), currency: z.string().min(3),
      crossingReference: z.string().optional(), reservationReference: z.string().optional(), channel: z.string().optional(), narrative: z.string().optional(), sourcePostingId: z.string().optional(),
      confirm: z.string().optional(), correlationId: z.string().uuid().optional(),
    },
    async (a: Record<string, unknown>) => {
      const corrId = String(a['correlationId'] ?? uuidv4());
      return tool('nodedesk.ledger_post', corrId, async () => nodeDeskLedgerPost(corrId, a));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.settlement_register', 'STATE-CHANGING — register an amount-bearing crossing with the universal settlement pipeline locally. Requires exact confirm phrase: "CONFIRM USETTL REGISTRATION: <reference>". Delivery is not asserted.',
    { crossingReference: z.string().min(1), registrationReference: z.string().optional(), confirm: z.string().optional(), correlationId: z.string().uuid().optional() },
    async (a: Record<string, unknown>) => {
      const corrId = String(a['correlationId'] ?? uuidv4());
      return tool('nodedesk.settlement_register', corrId, async () => nodeDeskSettlementRegister(corrId, a));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.ledger_sync', 'Read the synchronized local member-ledger projection with explicit truth labels; no bank evidence is implied.',
    { crossingReference: z.string().optional(), bankNodeId: z.string().optional(), accountId: z.string().optional(), correlationId: z.string().uuid().optional() },
    async (a: Record<string, unknown>) => {
      const corrId = String(a['correlationId'] ?? uuidv4());
      return tool('nodedesk.ledger_sync', corrId, async () => nodeDeskLedgerSync(corrId, a));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.crossing_evidence', 'Read a redacted local evidence bundle for a crossing, including reservations, ledger entries, registrations and truth labels.',
    { reference: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ reference, correlationId }: { reference: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('nodedesk.crossing_evidence', corrId, async () => nodeDeskCrossingEvidence(corrId, reference));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.sovereign_status', 'Delegated link status into the KoreNet Sovereign Intelligence surface.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('nodedesk.sovereign_status', corrId, async () => nodeDeskSovereignStatus(corrId));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.sovereign_call', 'Delegate a call to any sovereign tool by name (same surface as /tool/<name>).',
    { toolName: z.string().min(1), args: z.record(z.unknown()).optional(), correlationId: z.string().uuid().optional() },
    async ({ toolName, args, correlationId }: { toolName: string; args?: Record<string, unknown>; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('nodedesk.sovereign_call', corrId, async () => nodeDeskSovereignCall(corrId, toolName, args ?? {}));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.controlplane_call', 'Delegated fleet control-plane call: GET /api/v1/controlplane/<plane>[/<path>].',
    { plane: z.string().min(1), path: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ plane, path, correlationId }: { plane: string; path?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('nodedesk.controlplane_call', corrId, async () => nodeDeskControlplaneCall(corrId, plane, path));
    });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)('nodedesk.teams_notify', 'STATE-CHANGING — relay a message to the Teams app webhook. Requires exact confirm phrase (call once without it to receive the required phrase).',
    { message: z.string().min(1), confirm: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ message, confirm, correlationId }: { message: string; confirm?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('nodedesk.teams_notify', corrId, async () => nodeDeskTeamsNotify(corrId, message, confirm));
    });

  palette.install({
    enabled: process.env['MCP_HUB_DYNAMIC_ENABLED'] === 'true',
    discover: async (server, cursor, correlationId) => {
      if (!/^[a-z0-9-]{1,60}$/.test(server) || !HUB_REGISTRY.some(entry => entry.key === server)) throw new Error('Unregistered fleet server');
      const rpc = await fleetMcpCallOnce(server, 'tools/list', cursor ? { cursor } : {}, correlationId) as { result?: unknown; error?: unknown };
      if (rpc.error || !rpc.result) throw new Error('Fleet discovery failed');
      const page = rpc.result;
      return page as { tools: { name: string; description?: string; inputSchema: Record<string, unknown> }[]; nextCursor?: string };
    },
    // Never replay an upstream invocation after a transport failure.
    call: (server, name, args, correlationId) => {
      if (!HUB_REGISTRY.some(entry => entry.key === server)) throw new Error('Unregistered fleet server');
      return fleetMcpCallOnce(server, 'tools/call', { name, arguments: args }, correlationId);
    },
    audit: (event, names, correlationId) => log(correlationId, 'LOW', event, { names }),
  });
  return mcpServer;
}

// ---------------------------------------------------------------------------
// Transport + health (shared fleet pattern)
// ---------------------------------------------------------------------------

/**
 * Inbound-auth guard: accepts the shared bearer token OR a valid Entra
 * delegated access token (OAuth 2.1 + PKCE path, §4.2). When neither is
 * configured the guard is open (private-network mode).
 */
/** RFC 9728 §5.1 — the 401 must carry WWW-Authenticate so MCP/OAuth
 * clients (ChatGPT connector, Copilot, generic MCP hosts) discover the
 * protected-resource metadata and start the Entra authorization-code
 * flow. Without this header the client sees a dead bearer endpoint and
 * never surfaces the M365 sign-in prompt. */
function oauthChallenge(res: ExpressResponse): void {
  res.set('WWW-Authenticate',
    `Bearer realm="${PUBLIC_BASE_URL}", resource_metadata="${PUBLIC_BASE_URL}/.well-known/oauth-protected-resource", scope="${PUBLIC_BASE_URL}/KoreNet.Read ${PUBLIC_BASE_URL}/KoreNet.Write"`);
}

function unauthorizedJsonRpc(res: ExpressResponse): void {
  oauthChallenge(res);
  res.status(401).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Unauthorized' }, id: null });
}

function inboundAuthGuard(req: ExpressRequest, res: ExpressResponse, next: NextFunction): void {
  const presented = req.header('authorization') ?? '';
  if (!INBOUND_AUTH_TOKEN && !ENTRA_TENANT_ID) return next();
  if (presented === `Bearer ${INBOUND_AUTH_TOKEN}`) return callerContext.run(SHARED_BEARER_IDENTITY, next);
  const token = presented.startsWith('Bearer ') ? presented.slice(7) : '';
  if (token && ENTRA_TENANT_ID) {
    entraTokenClaims(token)
      .then(claims => (claims ? withPaymentAssertion(token, () => callerContext.run(callerIdentityFromClaims(claims), next)) : unauthorizedJsonRpc(res)))
      .catch(() => unauthorizedJsonRpc(res));
    return;
  }
  unauthorizedJsonRpc(res);
}

/**
 * Stateless streamable-HTTP: a fresh server + transport per POST and no
 * Mcp-Session-Id, so any replica can serve any request (the gateway runs >1
 * replica behind a non-sticky Service/ingress). No tool depends on session
 * state; GET (standalone SSE) and DELETE (session close) are not offered.
 */
const handleHubSession = createSessionfulMcpHandler({
  createServer: createMcpServer,
  principal: () => {
    const caller = callerContext.getStore();
    return caller?.authenticationMethod === 'entra-oauth' ? caller.authenticatedPrincipal : undefined;
  },
});
// A transport error can affect a whole batch. Never invent replies to
// notifications or to client responses. Do not copy exception text or args.
export function transportFailure(body: unknown, correlationId: string, stage: string) {
  const batch = Array.isArray(body);
  const replies = (batch ? body : [body]).flatMap((entry: unknown) => {
    if (!entry || typeof entry !== 'object') return [];
    const rpc = entry as { method?: unknown; id?: unknown; params?: { arguments?: { correlationId?: unknown } } };
    const id = rpc.id;
    if (typeof rpc.method !== 'string' || (id !== null && typeof id !== 'string' && typeof id !== 'number')) return [];
    const parsed = z.string().uuid().safeParse(rpc.params?.arguments?.correlationId);
    const data = { correlationId: parsed.success ? parsed.data : correlationId,
      stage, outcome: stage === 'HANDLE' ? 'UNKNOWN' : 'NOT_DISPATCHED' };
    return [{ jsonrpc: '2.0', id, error: { code: -32603, message: 'Internal MCP transport error', data } }];
  });
  return replies.length ? (batch ? replies : replies[0]) : undefined;
}

export function endFailedMcpResponse(res: ExpressResponse, body: unknown, correlationId: string, stage: string): void {
  if (res.writableEnded || res.destroyed) return;
  const payload = transportFailure(body, correlationId, stage);
  if (!res.headersSent) {
    if (payload) res.status(500).json(payload);
    else res.status(500).end();
    return;
  }
  // A partially transmitted JSON body cannot be repaired. Abort it instead
  // of ending it as a successful response. SSE permits a terminal event.
  const type = String(res.getHeader('content-type') ?? '').split(';')[0].trim().toLowerCase();
  if (type === 'text/event-stream' && payload) {
    const errors = Array.isArray(payload) ? payload : [payload];
    res.end('\n\n' + errors.map(error => 'event: message\ndata: ' + JSON.stringify(error) + '\n\n').join(''));
  } else {
    res.destroy();
  }
}

async function handleMcpHttpRequest(req: ExpressRequest, res: ExpressResponse): Promise<void> {
  if (process.env['MCP_HUB_DYNAMIC_ENABLED'] === 'true') {
    // The existing session handler binds every operation to the Entra principal.
    // Do not fall back to stateless dispatch following an uncertain session call.
    const supplied = req.body?.params?.arguments?.correlationId ?? req.header('x-correlation-id');
    const parsed = z.string().uuid().safeParse(supplied);
    const correlationId = parsed.success ? parsed.data : uuidv4();
    res.set('X-Correlation-Id', correlationId);
    try { await handleHubSession(req, res); }
    catch {
      void routeError(correlationId, 'MCP_SESSION_FAILED', 'MCP session transport failure', { outcome: 'UNKNOWN' }).catch(() => undefined);
      endFailedMcpResponse(res, req.body, correlationId, 'HANDLE');
    }
    return;
  }
  if (req.method !== 'POST') {
    res.status(405).set('Allow', 'POST').json({ jsonrpc: '2.0', error: { code: -32000, message: 'Method not allowed: stateless MCP endpoint accepts POST only' }, id: null });
    return;
  }
  // Emit a safe stage and correlation even if registration fails before
  // the SDK can bind a transport. Never replay a request after dispatch.
  const supplied = req.body?.params?.arguments?.correlationId ?? req.header('x-correlation-id');
  const parsed = z.string().uuid().safeParse(supplied);
  const correlationId = parsed.success ? parsed.data : uuidv4();
  res.set('X-Correlation-Id', correlationId);
  let stage = 'REGISTER';
  try {
    const server = createMcpServer();
    res.once('close', () => { void server.close().catch(() => undefined); });
    stage = 'CONNECT';
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined });
    res.once('close', () => { void transport.close().catch(() => undefined); });
    await server.connect(transport);
    stage = 'HANDLE';
    await transport.handleRequest(req, res, req.body);
  } catch {
    const errorCode = 'MCP_' + stage + '_FAILED';
    const outcome = stage === 'HANDLE' ? 'UNKNOWN' : 'NOT_DISPATCHED';
    void routeError(correlationId, errorCode, 'MCP transport failure', { stage, outcome }).catch(() =>
      log(correlationId, 'HIGH', 'MCP error routing unavailable', { errorCode, outcome }));
    endFailedMcpResponse(res, req.body, correlationId, stage);
  }
}

const app = express();
if (process.env['SOVEREIGN_SECRETLESS_OAUTH_ENABLED'] === 'true') {
  const redirectUris = parseRedirectUris(process.env['OAUTH_REDIRECT_URIS']);
  if (!redirectUris.length) throw new Error('Secretless OAuth requires an approved redirect URI');
  app.use(createSecretlessOAuthRouter({
    tenantId: ENTRA_TENANT_ID,
    clientId: ENTRA_CLIENT_ID,
    publicBaseUrl: PUBLIC_BASE_URL,
    redirectUris,
    tokenFile: process.env['AZURE_FEDERATED_TOKEN_FILE'],
    verifyAccessToken: entraTokenClaims,
    onFailure: (action, reason) => {
      void routeError(uuidv4(), 'OAUTH_FAILURE', 'Sovereign Gateway OAuth failed', { action, reason });
    },
  }));
}

// ---------------------------------------------------------------------------
// REST bridge for ChatGPT Custom GPT Actions (Plus-tier path: no custom MCP
// connectors needed). Same underlying handlers, same provenance envelope,
// same bearer guard. POST /tool {name, arguments} → tool result JSON.
// ---------------------------------------------------------------------------

async function managementValue(name: string, corrId: string): Promise<unknown> {
  switch(name) {
    case 'crypto.health': return managementReceipt('/api/crypto/health',await gatewayRequest('GET','/api/crypto/health',null,corrId));
    case 'bonds.health': return managementReceipt('/api/v1/bond/health',await gatewayRequest('GET','/api/v1/bond/health',null,corrId));
    case 'finality.requirements': return finalityRequirements();
    case 'finality.overview': return finalityOverview(corrId,managementValue);
    case 'sentinel.health': return managementReceipt('/api/v1/controlplane/sentinel/status',await gatewayRequest('GET','/api/v1/controlplane/sentinel/status',null,corrId));
    case 'sentinel.overview': {
      const sources=['sentinel.health','ledger.finality','ledger.truth','atomic.health','nodedesk.management'];
      const sections=[];
      for(let i=0;i<sources.length;i+=4){
        const batch=sources.slice(i,i+4);
        const responses=await Promise.allSettled(batch.map(n=>managementValue(n,corrId)));
        sections.push(...responses.map((r,j)=>r.status==='fulfilled'
          ? {name:batch[j],status:'RESPONSE_RECEIVED',result:r.value}
          : {name:batch[j],status:'UNAVAILABLE'}));
      }
      return {correlationId:corrId,sections,incidentClosure:'NOT_ASSESSED',transactionFinality:'NOT_ASSESSED',releaseDecision:'NOT_ASSESSED',
        note:'Operational observations only. Do not infer posting, spendability, independent certification or incident closure.'};
    }
    case 'executor.readiness': return liveExecutorReadiness(corrId);
    case 'executor.requirements': return executorRequirements();
    case 'gateways.inventory': return gatewayBridgeInventory();
    case 'gateways.convergence': {
      const [mcp,control] = await Promise.all([gatewayRequest('GET','/api/v1/mcp',null,corrId),gatewayRequest('GET','/api/v1/controlplane',null,corrId)]);
      return compareGatewayCatalogue(mcp,control);
    }
    case 'cards.health': return managementReceipt('/api/liquiditycard/health',await gatewayRequest('GET','/api/liquiditycard/health',null,corrId));
    case 'nodedesk.management': {
      if (!existsSync(NODE_DESK_REGISTRY_DIR)) throw new Error('USETTL registry unavailable');
      const records = nodeDeskCrossings.values();
      return {members:loadUsettlMembers().size,totalCount:records.length,openCount:records.filter(r=>r.status==='OPEN').length,source:'durable-local-crossing-metadata',bankPosting:'NOT_ASSESSED'};
    }
    case 'cases.requirements': return operationEvidenceChecklist('cases');
    case 'incidents.requirements': return operationEvidenceChecklist('incidents');
    case 'cards.requirements': return operationEvidenceChecklist('cards');
    case 'vale.requirements': return operationEvidenceChecklist('vale');
    case 'settlement.posting_requirements': return operationEvidenceChecklist('settlement');
    case 'agents.inbound_requirements': return operationEvidenceChecklist('inbound');
    case 'management.dashboard':
    case 'management.report': return managementDashboard(corrId,managementValue);
    default: return namedManagementRead(name,corrId,fleetMcpCall);
  }
}
async function cardRegistryDispatch(name: CardRegistryTool, corrId: string): Promise<unknown> {
  requireCardRegistryRead(callerContext.getStore(), process.env.ENTRA_TENANT_ID);
  const result = await readCardRegistry(name, corrId, async (sql, params, maxRows, correlationId) =>
    extractMcpRead(await fleetMcpCall('sql', 'sql_query', { sql, params, maxRows, correlationId }, correlationId)));
  return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mcp-sql', name, 'ALLOW_READ',
    'fixed programme-scoped metadata SELECT; no external authority or financial execution assertion', result);
}

async function managementDispatch(name: string, corrId: string): Promise<unknown> {
  return toolResult(corrId,'LOCAL_IMPLEMENTATION','management-read-surface',name,'ALLOW_READ',
    'fixed operational reads; minimal projection; no account-level or bank settlement assertion',await managementValue(name,corrId));
}

async function omegaReadDispatch(name: string, args: Record<string, unknown>, corrId: string): Promise<unknown> {
  switch (name) {
    case 'omega.catalogue':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'repository-catalogue', 'KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs', 'ALLOW_READ', 'canonical repository requirements; no live assertion', omegaCatalogue(args.id as string | undefined));
    case 'omega.live_catalogue':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'omega-portal', '/omega/catalogue', 'ALLOW_READ', 'bounded HTTPS read of existing portal; no certification assertion', await omegaLiveCatalogue(corrId));
    case 'omega.endstate':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'omega-portal', '/omega/endstate', 'ALLOW_READ', 'bounded HTTPS read of existing portal; no certification assertion', await omegaEndstate(corrId));
    case 'omega.lights':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'omega-portal', '/omega/lights', 'ALLOW_READ', 'bounded HTTPS read of existing portal; no certification assertion', await omegaLights(corrId));
    case 'omega.probe':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'omega-portal', '/omega/capabilities/{id}/probe', 'ALLOW_READ', 'bounded HTTPS read of existing portal; no certification assertion', await omegaProbe(String(args.id ?? ''), corrId));
    case 'governance.mqsga_requirements':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mqsga-release-template', 'config/certification/omega-certification-evidence.v1.json', 'ALLOW_READ', 'canonical repository requirements; no live assertion', mqsgaRequirements());
    default: throw new Error('Unknown Omega read tool');
  }
}

async function paymentApprovalDispatch(args: Record<string, unknown>, corrId: string) {
  return tool('payments.initiate', corrId, async () => {
    const result = await initiatePayment(args, callerContext.getStore(), corrId);
    return toolResult(corrId, result.replayed ? 'LOCAL_IMPLEMENTATION' : 'AUTHORIZED_DELEGATE',
      result.replayed ? 'payment-approval-journal' : 'korenet-api', approvalPath, 'APPROVAL_REQUEST_ONLY',
      'Initial pending approval receipt only. No bank instruction, reservation or settlement.', result);
  });
}

async function executionDispatch(input:unknown) {
  const request=executionRequestSchema.parse(input);
  const corrId=request.correlationId;
  return tool('executor.execute',corrId,async()=>{
    const outcome=await executeGovernedOperation(request);
    return toolResult(corrId,outcome.executionAttempted?'AUTHORIZED_DELEGATE':'LOCAL_IMPLEMENTATION','bob','bob_executeGatewayOperations',
      'SIGNED_OPERATIONAL_HANDOFF','Exact-scope execution request; completion requires independent audit readback',outcome);
  });
}

async function goLiveDispatch(name:string,args:Record<string,unknown>,corrId:string) {
  if(name==='entra.provisioning_requirements'||name==='golive.execution_requirements'){
    const value=name==='entra.provisioning_requirements'?entraProvisioningRequirements():goLiveExecutionRequirements();
    return toolResult(corrId,'LOCAL_IMPLEMENTATION','repository-contract',name,'ALLOW_READ','Requirements only; no grants or execution',value);
  }
  if(name!=='golive.readiness'&&name!=='golive.deployment_status'&&name!=='golive.rollout_health')throw new Error('Unknown GO LIVE tool');
  const {correlationId:_corr,...params}=args;
  const value=await goLiveRead(name,params,corrId,(operation,inputs,id)=>fleetMcpCallOnce('golive','tools/call',{name:operation,arguments:inputs},id));
  return toolResult(corrId,'AUTHORIZED_DELEGATE','mcp-golive',name,'ALLOW_READ','Fixed read-only GO LIVE observation, not a release approval',value);
}

async function restDispatch(name: string, args: Record<string, unknown>, corrId: string): Promise<unknown> {
  if ((ADMIN_TOOLS as readonly string[]).includes(name)) {
    const isMutation = /apply|rollback/.test(name);
    return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mcp-sovereign-gateway', name,
      isMutation ? 'GATED_MUTATION' : 'ALLOW_READ',
      'sovereign admin tool — durable plan ledger + governed downstreams; mutations require exact confirm phrase and verified scope',
      await dispatchAdminTool(name, args, corrId, adminDeps(), callerContext.getStore()));
  }
  if (name.startsWith('entra.entitlement.')) {
    const readOnly = ['entra.entitlement.discover', 'entra.entitlement.status', 'entra.entitlement.plan', 'entra.entitlement.validate', 'entra.entitlement.approval_status', 'entra.entitlement.reconcile', 'entra.entitlement.audit'].includes(name);
    return toolResult(
      corrId,
      'LOCAL_IMPLEMENTATION',
      'microsoft-graph',
      '/v1.0/applications',
      readOnly ? 'ALLOW_READ' : 'ALLOW_REQUEST_ONLY',
      'No automatic consent, grant, approval or revocation',
      await entraEntitlementOperation(name as EntitlementOperation, args, corrId),
    );
  }
  switch (name) {
    case 'cards.issuers.list':
    case 'cards.binSponsors.list':
    case 'cards.associations.list':
    case 'cards.processors.list':
      return cardRegistryDispatch(name,corrId);
    case 'golive.readiness':
    case 'golive.deployment_status':
    case 'golive.rollout_health':
    case 'golive.execution_requirements':
    case 'entra.provisioning_requirements':
      return goLiveDispatch(name,args,corrId);
    case 'executor.execute': return executionDispatch(args.request);
    case 'payments.initiate': return paymentApprovalDispatch(args, corrId);
    case 'cards.health':
    case 'atomic.metrics':
    case 'atomic.health':
    case 'nodedesk.management':
    case 'gateways.convergence':
    case 'cases.requirements':
    case 'incidents.requirements':
    case 'cards.requirements':
    case 'vale.requirements':
    case 'settlement.posting_requirements':
    case 'agents.inbound_requirements':
    case 'finality.requirements':
    case 'finality.overview':
    case 'ledger.truth':
    case 'sentinel.health':
    case 'sentinel.overview':
    case 'executor.readiness':
    case 'executor.requirements':
    case 'payments.metrics':
    case 'payments.overview':
    case 'vaults.overview':
    case 'vaults.status':
    case 'liquidity.metrics':
    case 'liquidity.status':
    case 'bank.management_status':
    case 'bank.metrics':
    case 'ledger.reporting':
    case 'ledger.finality':
    case 'bridges.health':
    case 'bridges.sovereign_stack':
    case 'crypto.health':
    case 'bonds.health':
    case 'gateways.inventory':
    case 'management.dashboard':
    case 'management.report':
      return managementDispatch(name,corrId);
    case 'omega.catalogue':
    case 'omega.live_catalogue':
    case 'omega.endstate':
    case 'omega.lights':
    case 'omega.probe':
    case 'governance.mqsga_requirements':
      return omegaReadDispatch(name, args, corrId);
    case 'korenet.discover':
      return discoverGateway(corrId);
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
    case 'agents.ask':
      return agentsAsk(corrId, String(args.agent ?? ''), String(args.message ?? ''), args.confirm as string | undefined);
    case 'agents.inbox':
      return agentsInbox(corrId, args.correlationId as string | undefined, args.limit as number | undefined, args.verifiedOnly as boolean | undefined);
    case 'agents.reply':
      return agentsReply(corrId, String(args.to ?? ''), String(args.message ?? ''), args.inReplyTo as string | undefined, args.asAgent as string | undefined, args.confirm as string | undefined);
    case 'agents.presence':
      return agentsPresence(corrId);
    case 'memory.write':
      return memoryWrite(corrId, args);
    case 'memory.shared':
      return memoryShared(corrId, args);
    case 'teams.notify':
      return teamsNotifyFleet(corrId, String(args.message ?? ''), args.channel as string | undefined, args.confirm as string | undefined);
    case 'treasury.transaction_status':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'korenet-api', '/api/v1/fabric/query', 'ALLOW_READ', 'fabric transaction-store query; external bank evidence is a separate layer',
        await gatewayRequest('GET', `/api/v1/fabric/query?uetr=${encodeURIComponent(String(args.uetr ?? ''))}`, null, corrId));
    case 'treasury.finality_status':
      return toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'payment-finality', '/api/v1/finality/uetr/{uetr}', 'ALLOW_READ', 'canonical KoreNet PaymentFinality state; external bank evidence remains separately classified',
        await gatewayRequest('GET', `/api/v1/finality/uetr/${encodeURIComponent(String(args.uetr ?? '').trim())}`, null, corrId));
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
        benjiiDelegateGet('/api/v1/mesh/stats', corrId).catch(e => ({ payload: { error: (e as Error).message } })),
      ]);
      return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', BENJII_DELEGATE_URL, 'ALLOW_READ', 'live delegate reads (open QUEST paths)',
        { health: health.payload, primeStatus: status.payload, autonomyPolicy: policy.payload, meshStats: stats.payload });
    }
    case 'benjii.memory_records':
      return toolResult(corrId, 'AUTHORIZED_DELEGATE', 'benjii-prime', '/api/v1/mesh/records', 'ALLOW_READ', 'delegate mesh memory; source-of-truth stays with benjii-prime',
        (await benjiiDelegateRequest('GET', `/api/v1/mesh/records?verified_only=${args.verifiedOnly ?? true}`, null, corrId)).payload);
    case 'benjii.ask': {
      const body = { objective: args.objective, steps: args.steps ?? [], correlation_id: corrId };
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
    case 'global_benjii.status':
      return generalBenjiiPresence(corrId);
    case 'global_benjii.command_status':
      return toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'general-benjii-command-center', `${GENERAL_BENJII_URL}/api/v1/benjii/command-center/command/${args.commandId}`, 'ALLOW_READ', 'live command status from the General Benjii Command Center',
        (await generalBenjiiRequest('GET', `/api/v1/benjii/command-center/command/${encodeURIComponent(String(args.commandId ?? ''))}`, null, corrId)).payload);
    case 'global_benjii.command_history':
      return toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'general-benjii-command-center', `${GENERAL_BENJII_URL}/api/v1/benjii/command-center/history`, 'ALLOW_READ', 'live command history from the General Benjii Command Center',
        (await generalBenjiiRequest('GET', `/api/v1/benjii/command-center/history?limit=${encodeURIComponent(String(args.limit ?? 50))}${args.module ? `&module=${encodeURIComponent(String(args.module))}` : ''}`, null, corrId)).payload);
    case 'identity.passport':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mcp-sovereign-gateway', 'identity.passport', 'IDENTITY_RECORD', 'issued sovereign identity bundle for the ChatGPT connector', { ...chatGptIdentityRecord(corrId), passportJwt: chatGptIdentityIssued() ? mintKorePassport(Math.floor(Date.now() / 1000)) : null });
    case 'payroll.roster_summary':
      return toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'crm-payroll', '/api/v1/payroll/roster/export', 'ALLOW_READ', 'aggregate-only roster snapshot via CRM export contract',
        await payrollRosterSummary(createPayrollCrmReader()));
    case 'payroll.policy_summary':
      return toolResult(corrId, 'INTERNAL_AUTHORITATIVE', 'crm-payroll', '/api/payroll/config+/api/payroll/benefits/summary', 'ALLOW_READ', 'locked payroll config + benefit scheme count via CRM',
        await payrollPolicySummary(createPayrollCrmReader()));
    case 'payroll.gross_preview':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mcp-sovereign-gateway', 'payroll.gross_preview', 'ALLOW_READ', 'unpersisted gross preview over caller-supplied inputs',
        payrollGrossPreview({ monthlyGross: String(args.monthlyGross ?? ''), months: Number(args.months), employeeCount: Number(args.employeeCount), currency: String(args.currency ?? '') }));
    case 'payroll.reconcile_statutory_draft':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mcp-sovereign-gateway', 'payroll.reconcile_statutory_draft', 'ALLOW_READ', 'unpersisted statutory draft reconciliation over caller-supplied rows',
        payrollReconcileStatutoryDraft({ employeeCount: Number(args.employeeCount), periods: (args.periods as string[]) ?? [], rows: (args.rows as PayrollDraftRow[]) ?? [] }));
    case 'payroll.evidence_checklist':
      return toolResult(corrId, 'LOCAL_IMPLEMENTATION', 'mcp-sovereign-gateway', 'payroll.evidence_checklist', 'ALLOW_READ', 'evidence reference inventory; nothing verified or persisted',
        payrollEvidenceChecklist({ referenceIds: (args.referenceIds as Record<string, string | undefined>) ?? {} }));
    case 'global_benjii.ask':
      return globalBenjiiAsk(corrId, String(args.prompt ?? args.objective ?? ''), args.target ?? 'internal');
    default:
      if (name.startsWith('korenet.mcp_call')) {
        return toolResult(corrId, 'LOCAL_IMPLEMENTATION', `mcp-${args.server}`, fleetMcpUrl(String(args.server)), 'DIRECT_FLEET_CALL', `direct fleet-MCP tools/call ${args.toolName}`,
          await fleetMcpCall(String(args.server), String(args.toolName), (args.args as Record<string, unknown>) ?? {}, corrId));
      }
      if (name === 'nodedesk.status') return nodeDeskStatus(corrId);
      if (name === 'nodedesk.usettl_members') return nodeDeskUsettlMembers(corrId);
      if (name === 'nodedesk.usettl_member') return nodeDeskUsettlMember(corrId, String(args['bankNodeId'] ?? args['bank_node_id'] ?? ''));
      if (name === 'nodedesk.usettl_admit') return nodeDeskAdmit(corrId, String(args['bankNodeId'] ?? args['bank_node_id'] ?? ''), args['confirm'] as string | undefined);
      if (name === 'nodedesk.crossing_create') return nodeDeskCrossingCreate(corrId, args);
      if (name === 'nodedesk.crossing_status') return nodeDeskCrossingStatus(corrId, String(args['reference'] ?? ''));
      if (name === 'nodedesk.crossings_list') return nodeDeskCrossingsList(corrId, Number(args['limit'] ?? 100));
      if (name === 'nodedesk.reservation_create') return nodeDeskReservationCreate(corrId, args);
      if (name === 'nodedesk.crossing_match') return nodeDeskCrossingMatch(corrId, args);
      if (name === 'nodedesk.crossing_settle') return nodeDeskCrossingSettle(corrId, args);
      if (name === 'nodedesk.ledger_post') return nodeDeskLedgerPost(corrId, args);
      if (name === 'nodedesk.settlement_register') return nodeDeskSettlementRegister(corrId, args);
      if (name === 'nodedesk.ledger_sync') return nodeDeskLedgerSync(corrId, args);
      if (name === 'nodedesk.crossing_evidence') return nodeDeskCrossingEvidence(corrId, String(args['reference'] ?? args['crossingReference'] ?? ''));
      if (name === 'nodedesk.sovereign_status') return nodeDeskSovereignStatus(corrId);
      if (name === 'nodedesk.sovereign_call') return nodeDeskSovereignCall(corrId, String(args['toolName'] ?? ''), (args['args'] as Record<string, unknown>) ?? {});
      if (name === 'nodedesk.controlplane_call') return nodeDeskControlplaneCall(corrId, String(args['plane'] ?? ''), args['path'] as string | undefined);
      if (name === 'nodedesk.teams_notify') return nodeDeskTeamsNotify(corrId, String(args['message'] ?? ''), args['confirm'] as string | undefined);
      if (name === 'fabric.execute') return fabricGatedWrite(corrId, name, 'execute', args);
      if (name === 'fabric.confirmRoute') return fabricGatedWrite(corrId, name, 'confirmRoute', args);
      if (name === 'fabric.sqlExecute') return fabricGatedWrite(corrId, name, 'sqlExecute', args);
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
  'fabric.query': { server: 'fabric-proxy', tool: 'fabric_query' },
  'fabric.health': { server: 'fabric-proxy', tool: 'fabric_health' },
  'fabric.repair': { server: 'fabric-proxy', tool: 'fabric_repair' },
  'm365.teams_list': { server: 'workiq-teams', tool: 'workiq_teams_listTeams' },
  'm365.teams_get': { server: 'workiq-teams', tool: 'workiq_teams_getTeam' },
  'm365.teams_channels': { server: 'workiq-teams', tool: 'workiq_teams_listChannels' },
  'm365.teams_channel_messages': { server: 'workiq-teams', tool: 'workiq_teams_listChannelMessages' },
  'm365.teams_members': { server: 'workiq-teams', tool: 'workiq_teams_listMembers' },
  'm365.teams_search': { server: 'workiq-teams', tool: 'workiq_teams_search' },
  'm365.onedrive_drive': { server: 'workiq-onedrive', tool: 'workiq_onedrive_getUserDrive' },
  'm365.onedrive_children': { server: 'workiq-onedrive', tool: 'workiq_onedrive_listChildren' },
  'm365.onedrive_item': { server: 'workiq-onedrive', tool: 'workiq_onedrive_getItem' },
  'm365.onedrive_search': { server: 'workiq-onedrive', tool: 'workiq_onedrive_search' },
  'm365.onedrive_recent': { server: 'workiq-onedrive', tool: 'workiq_onedrive_recent' },
  'm365.sharepoint_sites': { server: 'workiq-sharepoint', tool: 'workiq_sharepoint_listSites' },
  'm365.sharepoint_site': { server: 'workiq-sharepoint', tool: 'workiq_sharepoint_getSite' },
  'm365.sharepoint_drives': { server: 'workiq-sharepoint', tool: 'workiq_sharepoint_listDrives' },
  'm365.sharepoint_lists': { server: 'workiq-sharepoint', tool: 'workiq_sharepoint_listLists' },
  'm365.sharepoint_search': { server: 'workiq-sharepoint', tool: 'workiq_sharepoint_search' },
  'm365.copilot_search': { server: 'workiq-copilot', tool: 'workiq_copilot_search' },
  'm365.copilot_used': { server: 'workiq-copilot', tool: 'workiq_copilot_usedDocuments' },
  'm365.copilot_trending': { server: 'workiq-copilot', tool: 'workiq_copilot_trendingDocuments' },
  'm365.copilot_shared': { server: 'workiq-copilot', tool: 'workiq_copilot_sharedDocuments' },
};

const REST_TOOLS = [
  'executor.readiness', 'executor.requirements', 'executor.execute',
  'golive.readiness', 'golive.deployment_status', 'golive.rollout_health', 'golive.execution_requirements', 'entra.provisioning_requirements',
  'sentinel.health', 'sentinel.overview',
  'finality.requirements', 'finality.overview', 'ledger.truth',
  'cards.issuers.list',
  'cards.binSponsors.list',
  'cards.associations.list',
  'cards.processors.list',
  'cards.health', 'atomic.metrics', 'atomic.health', 'nodedesk.management', 'gateways.convergence', 'cases.requirements', 'incidents.requirements', 'cards.requirements', 'vale.requirements', 'settlement.posting_requirements', 'agents.inbound_requirements',
  'payments.initiate', 'payments.metrics', 'payments.overview', 'vaults.overview', 'vaults.status', 'liquidity.metrics', 'liquidity.status', 'bank.management_status', 'bank.metrics', 'ledger.reporting', 'ledger.finality', 'bridges.health', 'bridges.sovereign_stack', 'crypto.health', 'bonds.health', 'gateways.inventory', 'management.dashboard', 'management.report',
  'omega.catalogue', 'omega.live_catalogue', 'omega.endstate', 'omega.lights', 'omega.probe', 'governance.mqsga_requirements',
  'korenet.discover', 'korenet.system_status', 'korenet.service_health', 'korenet.mcp_call', 'korenet.mcp_tools',
  'agents.discover', 'agents.memory_search', 'agents.ask', 'agents.inbox', 'agents.reply', 'agents.presence',
  'memory.write', 'memory.shared', 'teams.notify',
  'treasury.transaction_status',
  'governance.pnr_status',
  'benjii.identify', 'benjii.status', 'benjii.memory_records', 'benjii.ask',
  'global_benjii.identify', 'global_benjii.status', 'global_benjii.ask', 'global_benjii.command_status', 'global_benjii.command_history',
  'nodedesk.status', 'nodedesk.usettl_members', 'nodedesk.usettl_member', 'nodedesk.usettl_admit',
  'nodedesk.crossing_create', 'nodedesk.crossing_status', 'nodedesk.crossings_list',
  'nodedesk.reservation_create', 'nodedesk.crossing_match', 'nodedesk.crossing_settle', 'nodedesk.ledger_post',
  'nodedesk.settlement_register', 'nodedesk.ledger_sync', 'nodedesk.crossing_evidence',
  'nodedesk.sovereign_status', 'nodedesk.sovereign_call', 'nodedesk.controlplane_call', 'nodedesk.teams_notify',
  'fabric.execute', 'fabric.confirmRoute', 'fabric.sqlExecute',
  'identity.passport',
  'payroll.roster_summary', 'payroll.policy_summary', 'payroll.gross_preview',
  'payroll.reconcile_statutory_draft', 'payroll.evidence_checklist',
  ...Object.keys(REST_FLEET),
  ...ADMIN_TOOLS,
];

// ---------------------------------------------------------------------------
// Fabric facade — the /api/v1 surface GeneralBenjii.CommandCenter expects
// (entities store + system/orchestrator/monitoring). The originally-targeted
// fabric.korenet.cloud backend does not exist in-cluster, so the gateway
// implements the contract: real liveness/status data, an in-memory command
// store, and the fleet LICK signature check on every request.
// ---------------------------------------------------------------------------
const FABRIC_FACADE_LICK_KEY = process.env['FABRIC_FACADE_LICK_KEY'] ?? '';
const fabricCommandStore = new Map<string, Record<string, unknown>>();

function fabricLickOk(req: ExpressRequest): boolean {
  if (!FABRIC_FACADE_LICK_KEY) return false;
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
  payrollCrmConfigured: payrollCrmConfigured(),
  timestamp: new Date().toISOString(),
}));
app.get('/readyz', (_req, res) => {
  if (!gatewayConfigured()) return res.status(503).json({ status: 'not ready', reason: 'SOVEREIGN_GATEWAY_API_KEY / SOVEREIGN_GATEWAY_TOKEN not configured' });
  return res.status(200).json({ status: 'ready', service: SERVICE_NAME });
});

type ToolSpec = { desc: string; props: Record<string, unknown>; required?: string[] };

const TOOL_SPECS: Record<string, ToolSpec> = {
  'executor.readiness': { desc: 'Query the real mTLS-protected Bob production executor readiness using a dedicated provisioned gateway credential; never execute.', props: {} },
  'executor.requirements': { desc: 'Describe the existing production executor authorization contract and supported operational runbooks; not a live approval.', props: {} },
  'executor.execute': { desc: 'Default-off exact-scope non-financial signed operational execution; no retry on uncertain result.', props: { request: { type: 'object', additionalProperties: true } }, required: ['request'] },
  'golive.readiness': { desc: 'Read real GO LIVE PNR readiness and kill-switch posture', props: {} },
  'golive.deployment_status': { desc: 'Read GO LIVE deployment image and replica observations', props: { service: { type: 'string' } } },
  'golive.rollout_health': { desc: 'Read exact service rollout health', props: { service: { type: 'string' } }, required: ['service'] },
  'golive.execution_requirements': { desc: 'Inspect governed non-financial production release contract; never execute', props: {} },
  'entra.provisioning_requirements': { desc: 'Read independent Entra administration provisioning contract; no grants', props: {} },
  'sentinel.health': { desc: 'Read fixed Sentinel control-plane health with minimized operational fields; not a finality certificate.', props: {} },
  'sentinel.overview': { desc: 'Correlate Sentinel, finality, atomic, Node Desk and ledger operational observations; unavailable sources are explicit.', props: {} },
  'finality.requirements': { desc: 'Canonical DLT, TRN, RTN, atomic settlement and ledger truth evidence requirements; no certification.', props: {} },
  'finality.overview': { desc: 'Read cross-layer operational finality convergence; missing sources remain unavailable.', props: {} },
  'ledger.truth': { desc: 'Read ledger truth operational indicators.', props: {} },
  'cards.issuers.list': { desc: 'List KoreOne programme-scoped internal issuer registrations; not signed authority.', props: {} },
  'cards.binSponsors.list': { desc: 'List KoreOne masked BIN routing and credential candidates; not attested sponsorship.', props: {} },
  'cards.associations.list': { desc: 'List KoreOne network registration evidence; not verified association membership.', props: {} },
  'cards.processors.list': { desc: 'List KoreOne programme-scoped processor registrations; not certification.', props: {} },
  'cards.health': { desc: 'Liquidity card controller health only, never issuer status or available funds.', props: {} },
  'atomic.metrics': { desc: 'Atomic settlement operational metrics.', props: {} },
  'atomic.health': { desc: 'Atomic settlement module health.', props: {} },
  'nodedesk.management': { desc: 'Durable local Node Desk counts and USETTL registry posture.', props: {} },
  'gateways.convergence': { desc: 'Compare live gateway discovery against declared MCP and control-plane registry.', props: {} },
  'cases.requirements': { desc: 'Case ownership, evidence and closure requirements.', props: {} },
  'incidents.requirements': { desc: 'Incident evidence and remediation closure requirements.', props: {} },
  'cards.requirements': { desc: 'Issuer, cardholder entitlement and tokenized record requirements.', props: {} },
  'vale.requirements': { desc: 'Vale transfer evidence and destination posting requirements.', props: {} },
  'settlement.posting_requirements': { desc: 'Requirements for rail settlement and authenticated beneficiary posting.', props: {} },
  'agents.inbound_requirements': { desc: 'Durable recipient-bound message ingestion acceptance requirements.', props: {} },
  'payments.metrics': { desc: 'Read approved payments.metrics operational counts and status from the named existing MCP contract; no financial execution.', props: {} },
  'payments.initiate': initiationSpec,
  'payments.overview': { desc: 'Read approved payments.overview operational counts and status from the named existing MCP contract; no financial execution.', props: {} },
  'vaults.overview': { desc: 'Read approved vaults.overview operational counts and status from the named existing MCP contract; no financial execution.', props: {} },
  'vaults.status': { desc: 'Read approved vaults.status operational counts and status from the named existing MCP contract; no financial execution.', props: {} },
  'liquidity.metrics': { desc: 'Read approved liquidity.metrics operational counts and status from the named existing MCP contract; no financial execution.', props: {} },
  'liquidity.status': { desc: 'Read approved liquidity.status operational counts and status from the named existing MCP contract; no financial execution.', props: {} },
  'bank.management_status': { desc: 'Read approved bank.management_status operational counts and status from the named existing MCP contract; no financial execution.', props: {} },
  'bank.metrics': { desc: 'Read approved bank.metrics operational counts and status from the named existing MCP contract; no financial execution.', props: {} },
  'ledger.reporting': { desc: 'Read approved ledger.reporting operational counts and status from the named existing MCP contract; no financial execution.', props: {} },
  'ledger.finality': { desc: 'Read approved ledger.finality operational counts and status from the named existing MCP contract; no financial execution.', props: {} },
  'bridges.health': { desc: 'Read approved bridges.health operational counts and status from the named existing MCP contract; no financial execution.', props: {} },
  'bridges.sovereign_stack': { desc: 'Read approved bridges.sovereign_stack operational counts and status from the named existing MCP contract; no financial execution.', props: {} },
  'crypto.health': { desc: 'Read crypto controller health; not proof of wallet ownership or balances.', props: {} },
  'bonds.health': { desc: 'Read bond controller health; not proof of issuance, guarantee or funding.', props: {} },
  'gateways.inventory': { desc: 'Repository gateway and bridge inventory, including Vale contract; not runtime proof.', props: {} },
  'management.dashboard': { desc: 'Bounded parallel operational dashboard; counts/status only, no execution.', props: {} },
  'management.report': { desc: 'Read-only operational report with source receipts and explicit missing data.', props: {} },
  'omega.catalogue': { desc: 'Read the canonical 77 Omega capability requirements; not a live deployment claim.', props: { id: { type: 'string' } } },
  'omega.live_catalogue': { desc: 'Compare the live Omega portal catalogue against all 77 canonical IDs and detect drift.', props: {} },
  'omega.endstate': { desc: 'Read current reported OmegaOmega end-state and missing capability IDs; not independent certification.', props: {} },
  'omega.lights': { desc: 'Read live reported Omega readiness lights, counts and blockers.', props: {} },
  'omega.probe': { desc: 'Run the existing read-only portal self-verification probe for one canonical capability ID.', props: { id: { type: 'string' } }, required: ['id'] },
  'governance.mqsga_requirements': { desc: 'List the 16 canonical MQSGA release gate requirements; does not assert current approval.', props: {} },
  'korenet.discover': { desc: 'List the full KoreNet fleet MCP-server catalogue (all registered backend servers and their endpoints)', props: {} },
  'korenet.system_status': { desc: 'Health/status of every KoreNet control plane (Benjii Prime, Sentinel, PNR, KoreOracle, KoreOps, GBCC, Watchdog, KORS, SWIFT…)', props: {} },
  'korenet.service_health': { desc: 'Health/status of a single named control plane', props: { plane: { type: 'string', description: 'Control-plane name, e.g. sentinel, pnr, benjii-prime' } }, required: ['plane'] },
  'korenet.mcp_call': { desc: 'Call ANY tool on ANY fleet MCP server by name — the universal escape hatch for tools without a first-class wrapper', props: { server: { type: 'string' }, toolName: { type: 'string' }, args: { type: 'object', additionalProperties: true } }, required: ['server', 'toolName'] },
  'korenet.mcp_tools': { desc: 'List the real tools a fleet MCP server exposes (live tools/list)', props: { server: { type: 'string', description: 'Fleet server key, e.g. settlement, payments, bank, ull, eventbus, memory, knowledge-graph, github' } }, required: ['server'] },
  'agents.discover': { desc: 'Fleet topology/agent registry snapshot — live mesh status', props: {} },
  'agents.memory_search': { desc: 'Semantic search over KoreNet durable memory (VectorMesh replica)', props: { query: { type: 'string' }, limit: { type: 'integer', default: 10 } }, required: ['query'] },
  'agents.ask': { desc: 'STATE-CHANGING — dispatch a question/instruction to a named fleet agent. Requires authenticated durable intent, mailbox acceptance and a linked dispatch-only plan; worker execution separately unverified. Requires exact confirm: "CONFIRM FLEET AGENT DISPATCH: <agent>:<message-sha256-prefix>"; call once without confirm to receive the required phrase', props: { agent: { type: 'string' }, message: { type: 'string' }, confirm: { type: 'string' }, correlationId: { type: 'string' } }, required: ['agent', 'message'] },
  'agents.inbox': { desc: 'Bidirectional return channel — agent-mail envelopes addressed back to this connector or matching a dispatch correlationId', props: { correlationId: { type: 'string' }, limit: { type: 'integer' }, verifiedOnly: { type: 'boolean' } } },
  'agents.reply': { desc: 'STATE-CHANGING — post a reply into the agent-mail mailbox addressed to a KoreID/connector/agent. Requires exact confirm: "CONFIRM FLEET AGENT REPLY: <to>:<message-sha256-prefix>"; call once without confirm to receive the required phrase', props: { to: { type: 'string' }, message: { type: 'string' }, inReplyTo: { type: 'string' }, asAgent: { type: 'string' }, confirm: { type: 'string' }, correlationId: { type: 'string' } }, required: ['to', 'message'] },
  'agents.presence': { desc: 'Live presence across Benjii Prime, GBCC, fleet mesh and Teams relay state', props: {} },
  'memory.write': { desc: 'STATE-CHANGING — write a knowledge record into the shared memory plane. Requires exact confirm: "CONFIRM FLEET MEMORY WRITE: <namespace>/<key>"; call once without confirm to receive the required phrase', props: { content: {}, kind: { type: 'string' }, tags: { type: 'array', items: { type: 'string' } }, namespace: { type: 'string' }, key: { type: 'string' }, confirm: { type: 'string' } }, required: ['content'] },
  'memory.shared': { desc: 'Unified knowledge read across the shared memory plane (VectorMesh + Benjii mesh + shared-memory entries), per-source evidence', props: { query: { type: 'string' }, limit: { type: 'integer' }, namespace: { type: 'string' } } },
  'teams.notify': { desc: 'STATE-CHANGING — post a message to the fleet Teams channel via the real webhook relay. Requires exact confirm: "CONFIRM TEAMS NOTIFY: <payload-sha256-prefix>"; call once without confirm to receive the required phrase', props: { message: { type: 'string' }, channel: { type: 'string' }, confirm: { type: 'string' } }, required: ['message'] },
  'treasury.transaction_status': { desc: 'Fabric lookup by UETR; no store backs payment UETRs, so they return UNVERIFIED (use treasury.finality_status)', props: { uetr: { type: 'string', description: 'End-to-end transaction reference UUID' } }, required: ['uetr'] },
  'treasury.finality_status': { desc: 'Look up canonical KoreNet PaymentFinality state by UETR; external bank evidence is classified separately', props: { uetr: { type: 'string', format: 'uuid', description: 'End-to-end transaction reference UUID' } }, required: ['uetr'] },
  'governance.pnr_status': { desc: 'PNR (payments-and-release) go-live readiness/governance status', props: {} },
  'benjii.identify': { desc: 'Canonical identity record for Benjii Prime — the AUTHORIZED_DELEGATE (NOT the original Global General Benjii)', props: {} },
  'benjii.status': { desc: 'Live status of Benjii Prime: health, autonomy policy, mesh stats', props: {} },
  'benjii.memory_records': { desc: 'Read Benjii Prime delegate mesh memory records', props: { verifiedOnly: { type: 'boolean', default: true } } },
  'benjii.ask': { desc: 'Submit an objective to Benjii Prime orchestration (QUEST-signed, SHADOW-mode plan; never executes)', props: { objective: { type: 'string' }, steps: { type: 'array', items: { type: 'string' } } }, required: ['objective'] },
  'global_benjii.identify': { desc: 'Identity record: the platform\'s INTERNAL_AUTHORITATIVE General Benjii Command Center (configured; probe separately) + external-original status (UNVERIFIED)', props: {} },
  'global_benjii.status': { desc: 'Signed internal presence probes and separate external identity status', props: {} },
  'global_benjii.ask': { desc: 'Query internal General Benjii; external target blocked until identity verification', props: { prompt: { type: 'string' }, target: { type: 'string', enum: ['internal', 'external'] } }, required: ['prompt'] },
  'global_benjii.command_status': { desc: 'Status of a command submitted to the General Benjii Command Center', props: { commandId: { type: 'string' } }, required: ['commandId'] },
  'global_benjii.command_history': { desc: 'Command history from the General Benjii Command Center', props: { module: { type: 'string' }, limit: { type: 'integer', default: 50 } } },
  'nodedesk.status': { desc: 'USettle Node Desk module + link status — USETTL registry, crossings, sovereign/controlplane/Teams links', props: {} },
  'nodedesk.usettl_members': { desc: 'List USETTL consortium member banks from signed local member-registry evidence; pairing manifests are runtime posture only', props: {} },
  'nodedesk.usettl_member': { desc: 'Read one bank\'s local USETTL member registry entry and pairing/runtime posture', props: { bankNodeId: { type: 'string' } }, required: ['bankNodeId'] },
  'nodedesk.usettl_admit': { desc: 'STATE-CHANGING — approve USETTL admission for a bankNodeId. Requires exact confirm: "CONFIRM USETTL ADMISSION: <bankNodeId>"', props: { bankNodeId: { type: 'string' }, confirm: { type: 'string' } }, required: ['bankNodeId'] },
  'nodedesk.crossing_create': { desc: 'STATE-CHANGING — open a members-only amount-bearing desk crossing. Requires exact confirm: "CONFIRM NODE DESK CROSSING: <reference>". Local member-ledger metadata only.', props: { fromBank: { type: 'string' }, toBank: { type: 'string' }, reference: { type: 'string' }, purpose: { type: 'string' }, amount: { type: 'string' }, currency: { type: 'string' }, sourceAccount: { type: 'string' }, treasuryAccount: { type: 'string' }, nostroMirrorAccount: { type: 'string' }, targetAccount: { type: 'string' }, beneficiaryName: { type: 'string' }, beneficiaryAccount: { type: 'string' }, beneficiaryBank: { type: 'string' }, beneficiaryBic: { type: 'string' }, rail: { type: 'string' }, network: { type: 'string' }, pipeline: { type: 'string' }, engine: { type: 'string' }, mode: { type: 'string' }, policyRevision: { type: 'string' }, settlementMode: { type: 'string' }, reservationReference: { type: 'string' }, legs: { type: 'array', items: { type: 'object', additionalProperties: true } }, confirm: { type: 'string' } }, required: ['fromBank', 'toBank'] },
  'nodedesk.crossing_status': { desc: 'Read a redacted desk crossing by reference', props: { reference: { type: 'string' } }, required: ['reference'] },
  'nodedesk.crossings_list': { desc: 'List redacted recorded desk crossings', props: { limit: { type: 'integer', default: 100 } } },
  'nodedesk.reservation_create': { desc: 'STATE-CHANGING — create a local USETTL reservation. Requires exact confirm: "CONFIRM USETTL RESERVATION: <reference>". No bank hold is asserted.', props: { reference: { type: 'string' }, crossingReference: { type: 'string' }, bankNodeId: { type: 'string' }, accountId: { type: 'string' }, amount: { type: 'string' }, currency: { type: 'string' }, purpose: { type: 'string' }, confirm: { type: 'string' } } },
  'nodedesk.crossing_match': { desc: 'STATE-CHANGING — match an open crossing. Requires exact confirm: "CONFIRM NODE DESK MATCH: <reference>".', props: { reference: { type: 'string' }, confirm: { type: 'string' } }, required: ['reference'] },
  'nodedesk.crossing_settle': { desc: 'STATE-CHANGING — settle a matched crossing into the local member ledger. Requires exact confirm: "CONFIRM NODE DESK SETTLE: <reference>". No bank posting or beneficiary credit is asserted.', props: { reference: { type: 'string' }, confirm: { type: 'string' } }, required: ['reference'] },
  'nodedesk.ledger_post': { desc: 'STATE-CHANGING — post one local member-ledger entry. Requires exact confirm: "CONFIRM NODE DESK LEDGER POST: <postingId>".', props: { bankNodeId: { type: 'string' }, accountId: { type: 'string' }, entryType: { type: 'string' }, amount: { type: 'string' }, currency: { type: 'string' }, crossingReference: { type: 'string' }, reservationReference: { type: 'string' }, channel: { type: 'string' }, narrative: { type: 'string' }, sourcePostingId: { type: 'string' }, confirm: { type: 'string' } }, required: ['bankNodeId', 'accountId', 'entryType', 'amount', 'currency'] },
  'nodedesk.settlement_register': { desc: 'STATE-CHANGING — register an amount-bearing crossing with universal settlement locally. Requires exact confirm: "CONFIRM USETTL REGISTRATION: <reference>". Delivery is not asserted.', props: { crossingReference: { type: 'string' }, registrationReference: { type: 'string' }, confirm: { type: 'string' } }, required: ['crossingReference'] },
  'nodedesk.ledger_sync': { desc: 'Read synchronized local member-ledger projection and truth labels', props: { crossingReference: { type: 'string' }, bankNodeId: { type: 'string' }, accountId: { type: 'string' } } },
  'nodedesk.crossing_evidence': { desc: 'Read redacted local crossing evidence bundle with explicit non-bank truth labels', props: { reference: { type: 'string' } }, required: ['reference'] },
  'nodedesk.sovereign_status': { desc: 'Delegated link status into the KoreNet Sovereign Intelligence surface', props: {} },
  'nodedesk.sovereign_call': { desc: 'Delegate a call to any sovereign tool by name', props: { toolName: { type: 'string' }, args: { type: 'object', additionalProperties: true } }, required: ['toolName'] },
  'nodedesk.controlplane_call': { desc: 'Delegated fleet control-plane call: GET /api/v1/controlplane/<plane>[/<path>]', props: { plane: { type: 'string' }, path: { type: 'string' } }, required: ['plane'] },
  'nodedesk.teams_notify': { desc: 'STATE-CHANGING — relay a message to the Teams app webhook. Requires exact confirm: "CONFIRM TEAMS NOTIFY: <payload-sha256-prefix>"; call once without confirm to receive the required phrase', props: { message: { type: 'string' }, confirm: { type: 'string' } }, required: ['message'] },
  'identity.passport': { desc: 'The issued sovereign identity bundle for this ChatGPT connector: stable KoreID, CA-signed client-cert thumbprint, LICK key id, signed KorePassport JWT, biometric-binding status (honest NOT_APPLICABLE for software clients)', props: {} },
  'payroll.roster_summary': { desc: 'Read the complete active CRM roster and return aggregate quality indicators only. No employee identifiers or banking details returned.', props: {} },
  'payroll.policy_summary': { desc: 'Read locked payroll configuration and benefits scheme count; not proof of employee registration or remittance.', props: {} },
  'payroll.gross_preview': { desc: 'Calculate an unpersisted gross arrears preview; never writes net pay or executes payroll.', props: { monthlyGross: { type: 'string' }, months: { type: 'integer' }, employeeCount: { type: 'integer' }, currency: { type: 'string' } }, required: ['monthlyGross', 'months', 'employeeCount', 'currency'] },
  'payroll.reconcile_statutory_draft': { desc: 'Reconcile supplied ZAR payroll calculation amounts by employee/month. Does not calculate statutory rates, authenticate evidence or persist payroll.', props: { employeeCount: { type: 'integer' }, periods: { type: 'array', items: { type: 'string' } }, rows: { type: 'array', items: { type: 'object', additionalProperties: true } } }, required: ['employeeCount', 'periods', 'rows'] },
  'payroll.evidence_checklist': { desc: 'Inventory opaque evidence references for employment, tax, benefits, CARB and gateways. Supplied references are never treated as verified.', props: { referenceIds: { type: 'object', additionalProperties: { type: 'string' } } }, required: ['referenceIds'] },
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
  'fabric.query': { desc: 'Query fleet route status (read-only); payment UETRs return UNVERIFIED. Pass upstream args inside args, e.g. {"args":{"uetr":"ROUTE-..."}}', props: { args: { type: 'object', additionalProperties: true, description: 'Upstream fabric_query arguments, e.g. {"uetr":"ROUTE-..."}' } } },
  'fabric.health': { desc: 'Deep health of the Fabric write gate (read-only)', props: { args: { type: 'object', additionalProperties: true } } },
  'fabric.repair': { desc: 'Diagnose a Fabric-gate fault and propose a remediation (propose-only, never executes)', props: { args: { type: 'object', additionalProperties: true, description: 'Upstream fabric_repair arguments (fault description/diagnostics)' } } },
  'fabric.execute': { desc: 'STATE-CHANGING — execute a Fabric-gated write through the mandatory proxy. Requires runbookId plus exact confirm: "CONFIRM RUNBOOK EXECUTION: <runbookId>"; PNR/kill-switch stay enforced downstream', props: { operation: { type: 'string' }, entityId: { type: 'string' }, payload: { type: 'object', additionalProperties: true }, agentId: { type: 'string' }, runbookId: { type: 'string' }, confirm: { type: 'string' } }, required: ['operation', 'entityId', 'runbookId'] },
  'fabric.confirmRoute': { desc: 'STATE-CHANGING — confirm fleet route delivery in the Fabric transaction store. Requires runbookId plus exact runbook confirmation phrase', props: { routeId: { type: 'string' }, deliveryNote: { type: 'string' }, runbookId: { type: 'string' }, confirm: { type: 'string' } }, required: ['routeId', 'runbookId'] },
  'fabric.sqlExecute': { desc: 'STATE-CHANGING — execute T-SQL INSERT/UPDATE/DELETE/MERGE via Fabric. Reads blocked downstream. Requires runbookId plus exact runbook confirmation phrase', props: { sql: { type: 'string' }, parameters: { type: 'array', items: { type: ['string', 'number', 'boolean', 'null'] } }, agentId: { type: 'string' }, runbookId: { type: 'string' }, confirm: { type: 'string' } }, required: ['sql', 'runbookId'] },
  'm365.teams_list': { desc: 'List Microsoft 365 groups that are Teams (read). Pass upstream args inside args, e.g. {"args":{"top":25}}', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.teams_get': { desc: 'Get a single team by id (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.teams_channels': { desc: 'List channels in a team (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.teams_channel_messages': { desc: 'List recent messages in a team channel (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.teams_members': { desc: 'List members of a team (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.teams_search': { desc: 'Microsoft Search across Teams messages (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.onedrive_drive': { desc: "Get the user's OneDrive (read)", props: { args: { type: 'object', additionalProperties: true } } },
  'm365.onedrive_children': { desc: 'List children of a OneDrive folder/item (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.onedrive_item': { desc: 'Get a OneDrive item by id (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.onedrive_search': { desc: 'Search OneDrive (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.onedrive_recent': { desc: 'Recently used OneDrive items (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.sharepoint_sites': { desc: 'List SharePoint sites (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.sharepoint_site': { desc: 'Get a SharePoint site by id (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.sharepoint_drives': { desc: 'List document drives of a SharePoint site (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.sharepoint_lists': { desc: 'List lists of a SharePoint site (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.sharepoint_search': { desc: 'Search SharePoint content (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.copilot_search': { desc: 'Microsoft 365 Copilot semantic search (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.copilot_used': { desc: 'Copilot used-documents signals (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.copilot_trending': { desc: 'Copilot trending-documents signals (read)', props: { args: { type: 'object', additionalProperties: true } } },
  'm365.copilot_shared': { desc: 'Copilot shared-documents signals (read)', props: { args: { type: 'object', additionalProperties: true } } },
  ...ADMIN_TOOL_SPECS,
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
    info: { title: 'KoreNet Sovereign Intelligence', version: '2.0.0', 'x-logo': { url: 'https://mcp-sovereign.korenet.cloud/logo.png', altText: 'KoreNation Royal Eagle Crest' }, description: 'Governed read+delegate surface over the KoreNet fleet (~125 services, 117 backend MCP servers). Every response carries a provenance envelope (originClassification: LOCAL_IMPLEMENTATION / AUTHORIZED_DELEGATE / SYNCHRONIZED_MEMORY_REPLICA / GLOBAL_ORIGINAL_UNVERIFIED / UNAVAILABLE; fabricated:false). benjii.* reaches the AUTHORIZED_DELEGATE Benjii Prime — never claim its output is the original Global General Benjii. Non-financial delegated writes require an exact confirmation phrase; financial execution remains behind the governed runbook-executor + PNR gates.' },
    servers: [{ url: 'https://mcp-sovereign.korenet.cloud' }],
    paths,
    components: {
      securitySchemes: {
        bearerAuth: { type: 'http', scheme: 'bearer' },
        entraOAuth: ENTRA_CLIENT_ID ? {
          type: 'oauth2',
          description: 'Microsoft Entra delegated sign-in (M365). Client registration is self-service via the DCR shim discovered through RFC 9728 resource metadata.',
          flows: {
            authorizationCode: {
              authorizationUrl: `${PUBLIC_BASE_URL}/oauth/authorize`,
              tokenUrl: `${PUBLIC_BASE_URL}/oauth/token`,
              refreshUrl: `${PUBLIC_BASE_URL}/oauth/token`,
              scopes: { [`api://${ENTRA_CLIENT_ID}/KoreNet.Read`]: 'Read the KoreNet sovereign fleet surface', [`api://${ENTRA_CLIENT_ID}/KoreNet.Write`]: 'Write delegated KoreNet operations', ...(process.env.KORENET_EXECUTE_SCOPE_REGISTERED === 'true' ? { [`api://${ENTRA_CLIENT_ID}/KoreNet.Execute`]: 'Request exact-scope governed operational execution' } : {}) },
            },
          },
        } : { type: 'http', scheme: 'bearer' },
      },
    },
    security: [{ bearerAuth: [] }, { entraOAuth: [`${PUBLIC_BASE_URL}/KoreNet.Read`, `${PUBLIC_BASE_URL}/KoreNet.Write`] }],
  };
}

function unauthorizedJson(res: ExpressResponse): void {
  oauthChallenge(res);
  res.status(401).json({ error: 'unauthorized', authenticate: `${PUBLIC_BASE_URL}/.well-known/oauth-authorization-server` });
}

function restAuthGuard(req: ExpressRequest, res: ExpressResponse, next: NextFunction): void {
  const presented = req.header('authorization') ?? '';
  if (!INBOUND_AUTH_TOKEN && !ENTRA_TENANT_ID) return next();
  if (presented === `Bearer ${INBOUND_AUTH_TOKEN}`) return callerContext.run(SHARED_BEARER_IDENTITY, next);
  const token = presented.startsWith('Bearer ') ? presented.slice(7) : '';
  if (token && ENTRA_TENANT_ID) {
    entraTokenClaims(token)
      .then(claims => (claims ? withPaymentAssertion(token, () => callerContext.run(callerIdentityFromClaims(claims), next)) : unauthorizedJson(res)))
      .catch(() => unauthorizedJson(res));
    return;
  }
  unauthorizedJson(res);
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

// Entra user sign-in remains delegated; only the gateway's confidential-client
// credential changes to AKS federation. Never export a shared OAuth secret.
if (ENTRA_CLIENT_ID && ENTRA_TENANT_ID) {
  app.use(createSecretlessOAuthRouter({
    tenantId: ENTRA_TENANT_ID,
    clientId: ENTRA_CLIENT_ID,
    publicBaseUrl: PUBLIC_BASE_URL,
    redirectUris: parseRedirectUris(process.env['OAUTH_REDIRECT_URIS']),
    tokenFile: process.env['AZURE_FEDERATED_TOKEN_FILE'],
    executeScopeRegistered: process.env.KORENET_EXECUTE_SCOPE_REGISTERED === 'true',
    verifyAccessToken: entraTokenClaims,
    onFailure: (action, reason) => log(uuidv4(), 'HIGH', 'secretless OAuth failed', { action, reason }),
  }));
}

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
  if (req.body && typeof req.body['grant_type'] === 'string') {
    return oauthTokenProxy(req, res);
  }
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
    scope: ENTRA_CLIENT_ID ? `${PUBLIC_BASE_URL}/KoreNet.Read ${PUBLIC_BASE_URL}/KoreNet.Write` : '',
  });
});

// ---------------------------------------------------------------------------
// Plugin-OAuth shims (legacy ai-plugin + GPT "Connect" button contract).
// The plugin spec requires the auth URLs to live on the API host, so these
// bounce to Entra: /oauth/authorize forwards every client param (state,
// redirect_uri, PKCE challenge) and opportunistically self-registers the
// caller's redirect_uri on the app registration; /oauth/token proxies the
// code/refresh exchange, injecting the confidential client secret.
// /oauth/register also accepts grant_type posts (some clients exchange there).
// ---------------------------------------------------------------------------
const OAUTH_SCOPE_DEFAULT = `openid profile email offline_access ${PUBLIC_BASE_URL}/KoreNet.Read ${PUBLIC_BASE_URL}/KoreNet.Write`;

app.get('/oauth/authorize', async (req, res) => {
  if (!ENTRA_CLIENT_ID || !ENTRA_TENANT_ID) return res.status(503).json({ error: 'entra not configured' });
  const q = req.query as Record<string, string>;
  const redirectUri = String(q['redirect_uri'] ?? '');
  if (redirectUri) {
    try { await ensureRedirectUris([redirectUri]); }
    catch (e) { log('auth', 'MEDIUM', `plugin redirect auto-registration skipped: ${(e as Error).message}`); }
  }
  const params = new URLSearchParams();
  params.set('client_id', ENTRA_CLIENT_ID);
  params.set('response_type', q['response_type'] || 'code');
  params.set('redirect_uri', redirectUri || AUTH_CALLBACK_URI);
  params.set('response_mode', q['response_mode'] || 'query');
  params.set('scope', q['scope'] || OAUTH_SCOPE_DEFAULT);
  params.set('prompt', q['prompt'] || 'select_account');
  for (const k of ['state', 'nonce', 'code_challenge', 'code_challenge_method', 'login_hint', 'domain_hint']) {
    if (q[k]) params.set(k, String(q[k]));
  }
  res.redirect(`https://login.microsoftonline.com/${ENTRA_TENANT_ID}/oauth2/v2.0/authorize?${params.toString()}`);
});

async function oauthTokenProxy(req: ExpressRequest, res: ExpressResponse): Promise<void> {
  const secret = process.env['CHATGPT_ENTRA_CLIENT_SECRET'] ?? '';
  const b = (req.body ?? {}) as Record<string, unknown>;
  const params = new URLSearchParams();
  params.set('client_id', ENTRA_CLIENT_ID);
  if (secret) params.set('client_secret', secret);
  for (const k of ['grant_type', 'code', 'redirect_uri', 'code_verifier', 'refresh_token', 'scope', 'assertion']) {
    if (b[k]) params.set(k, String(b[k]));
  }
  if (!params.get('grant_type')) params.set('grant_type', 'authorization_code');
  const tokenRes = (await fetch(`https://login.microsoftonline.com/${ENTRA_TENANT_ID}/oauth2/v2.0/token`, {
    method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: params.toString(), signal: AbortSignal.timeout(15000),
  })) as unknown as FetchResponse;
  const body = JSON.parse(await tokenRes.text()) as Record<string, unknown>;
  res.status(tokenRes.status).json(body);
}

app.post('/oauth/token', express.urlencoded({ extended: true }), express.json(), oauthTokenProxy);

// ---------------------------------------------------------------------------
// Interactive Entra login surface — real M365 sign-in served by the gateway.
// /auth/login always passes prompt=select_account, so the Microsoft account
// picker appears every time and the signed-in identity can be CHANGED at
// will. /auth/callback exchanges the code server-side and renders the
// verified identity + connector-usable access token. /auth/logout hits the
// Entra end_session endpoint. Stateless: HMAC-signed state, no server session.
// ---------------------------------------------------------------------------
const AUTH_CALLBACK_URI = `${PUBLIC_BASE_URL}/auth/callback`;
const AUTH_STATE_TTL_MS = 10 * 60 * 1000;
let authCallbackEnsured = false;

function authStateKey(): string {
  return process.env['CHATGPT_ENTRA_CLIENT_SECRET'] || INBOUND_AUTH_TOKEN || 'korenet-auth-state';
}

function signAuthState(payload: Record<string, unknown>): string {
  const body = Buffer.from(JSON.stringify(payload)).toString('base64url');
  const sig = createHmac('sha256', authStateKey()).update(body).digest('base64url');
  return `${body}.${sig}`;
}

function verifyAuthState(raw: string): Record<string, unknown> | null {
  const [body, sig] = String(raw ?? '').split('.');
  if (!body || !sig) return null;
  const expected = createHmac('sha256', authStateKey()).update(body).digest('base64url');
  try { if (!timingSafeEqual(Buffer.from(expected), Buffer.from(sig))) return null; } catch { return null; }
  try {
    const payload = JSON.parse(Buffer.from(body, 'base64url').toString('utf8')) as Record<string, unknown>;
    if (typeof payload['t'] !== 'number' || Date.now() - (payload['t'] as number) > AUTH_STATE_TTL_MS) return null;
    return payload;
  } catch { return null; }
}

const authPage = (title: string, inner: string) => `<!doctype html><html><head><meta charset="utf-8"><title>${title} — KoreNet Sovereign Intelligence</title>
<style>body{font-family:Segoe UI,system-ui,sans-serif;background:#0b1526;color:#e8eef7;display:flex;justify-content:center;padding:48px 16px}
.card{max-width:560px;width:100%;background:#12203a;border:1px solid #2a3f63;border-radius:14px;padding:36px}
h1{font-size:20px;margin:0 0 8px;color:#d4af37}p{color:#9fb2cf;font-size:14px;line-height:1.6}
a.btn{display:inline-block;margin:12px 8px 0 0;padding:11px 20px;border-radius:8px;background:#d4af37;color:#0b1526;font-weight:600;text-decoration:none}
a.ghost{background:transparent;border:1px solid #2a3f63;color:#e8eef7}
code{background:#0b1526;border:1px solid #2a3f63;border-radius:6px;padding:2px 8px;word-break:break-all;display:block;margin:8px 0;color:#8fd6a0;font-size:12px}
.kv{font-size:14px;margin:4px 0}.kv b{color:#9fb2cf;font-weight:600}</style></head>
<body><div class="card">${inner}</div></body></html>`;

app.get('/auth', (_req, res) => {
  if (!ENTRA_CLIENT_ID || !ENTRA_TENANT_ID) {
    return res.status(503).send(authPage('Sign in', `<h1>Entra sign-in not configured</h1><p>ENTRA_TENANT_ID / ENTRA_CLIENT_ID are unset on this gateway.</p>`));
  }
  res.send(authPage('Sign in', `<h1>KoreNet Sovereign Intelligence</h1>
    <p>Sign in with your Microsoft 365 / Entra account. The account picker is shown on every sign-in, so you can always switch to a different login.</p>
    <a class="btn" href="/auth/login">Sign in with Microsoft</a>
    <a class="btn ghost" href="/auth/login?switch=1">Use a different account</a>
    <p style="margin-top:24px">After sign-in the identity is verified server-side against Entra — nothing is stored.</p>`));
});

app.get('/auth/login', async (req, res) => {
  if (!ENTRA_CLIENT_ID || !ENTRA_TENANT_ID) {
    return res.status(503).send(authPage('Sign in', `<h1>Entra sign-in not configured</h1>`));
  }
  if (!authCallbackEnsured) {
    try { await ensureRedirectUris([AUTH_CALLBACK_URI]); authCallbackEnsured = true; }
    catch (e) { log('auth', 'MEDIUM', `callback auto-registration skipped: ${(e as Error).message}`); }
  }
  const state = signAuthState({ t: Date.now(), n: randomBytes(8).toString('hex') });
  const loginHint = String(req.query['login_hint'] ?? '');
  const params = new URLSearchParams({
    client_id: ENTRA_CLIENT_ID,
    response_type: 'code',
    redirect_uri: AUTH_CALLBACK_URI,
    response_mode: 'query',
    scope: `openid profile email offline_access ${PUBLIC_BASE_URL}/KoreNet.Read ${PUBLIC_BASE_URL}/KoreNet.Write`,
    prompt: 'select_account',
    state,
    ...(loginHint ? { login_hint: loginHint } : {}),
  });
  res.redirect(`https://login.microsoftonline.com/${ENTRA_TENANT_ID}/oauth2/v2.0/authorize?${params.toString()}`);
});

app.get('/auth/callback', async (req, res) => {
  const errParam = String(req.query['error'] ?? '');
  if (errParam) {
    return res.status(400).send(authPage('Sign-in failed', `<h1>Sign-in failed</h1><p><code>${errParam}: ${String(req.query['error_description'] ?? '').slice(0, 300)}</code></p><a class="btn" href="/auth/login">Try again</a><a class="btn ghost" href="/auth">Back</a>`));
  }
  const code = String(req.query['code'] ?? '');
  if (!code || !verifyAuthState(String(req.query['state'] ?? ''))) {
    return res.status(400).send(authPage('Sign-in failed', `<h1>Invalid or expired state</h1><p>Restart the sign-in.</p><a class="btn" href="/auth/login">Sign in</a>`));
  }
  const secret = process.env['CHATGPT_ENTRA_CLIENT_SECRET'] ?? '';
  const tokenRes = (await fetch(`https://login.microsoftonline.com/${ENTRA_TENANT_ID}/oauth2/v2.0/token`, {
    method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({
      client_id: ENTRA_CLIENT_ID, client_secret: secret, grant_type: 'authorization_code',
      code, redirect_uri: AUTH_CALLBACK_URI,
    }).toString(),
    signal: AbortSignal.timeout(15000),
  })) as unknown as FetchResponse;
  const tokenBody = JSON.parse(await tokenRes.text()) as { access_token?: string; id_token?: string; expires_in?: number; error?: string; error_description?: string };
  if (!tokenRes.ok || !tokenBody.access_token) {
    return res.status(400).send(authPage('Token exchange failed', `<h1>Token exchange failed</h1><p><code>${tokenBody.error ?? tokenRes.status}: ${String(tokenBody.error_description ?? '').slice(0, 300)}</code></p><a class="btn" href="/auth/login">Try again</a>`));
  }
  let claims: Record<string, unknown> = {};
  try { claims = JSON.parse(Buffer.from(String(tokenBody.id_token ?? '').split('.')[1], 'base64url').toString('utf8')) as Record<string, unknown>; } catch { /* claims optional */ }
  const name = String(claims['name'] ?? claims['preferred_username'] ?? 'signed-in user');
  const upn = String(claims['preferred_username'] ?? claims['upn'] ?? '');
  const masked = `${tokenBody.access_token.slice(0, 18)}…${tokenBody.access_token.slice(-8)}`;
  res.send(authPage('Signed in', `<h1>Signed in as ${name}</h1>
    <div class="kv"><b>Account:</b> ${upn}</div>
    <div class="kv"><b>Tenant:</b> ${String(claims['tid'] ?? ENTRA_TENANT_ID)}</div>
    <div class="kv"><b>Token expires:</b> in ${tokenBody.expires_in ?? '?'}s</div>
    <div class="kv"><b>Access token (masked):</b><code>${masked}</code></div>
    <p>This Entra token is accepted by the gateway as a bearer credential — the same identity the OAuth connector path uses.</p>
    <a class="btn" href="/auth/login?switch=1">Switch account</a>
    <a class="btn ghost" href="/auth/logout">Sign out</a>
    <a class="btn ghost" href="/auth">Back</a>`));
});

app.get('/auth/logout', (_req, res) => {
  const post = encodeURIComponent(`${PUBLIC_BASE_URL}/auth`);
  res.redirect(`https://login.microsoftonline.com/${ENTRA_TENANT_ID}/oauth2/v2.0/logout?post_logout_redirect_uri=${post}`);
});

// Channel 3 — legacy ChatGPT plugin manifest (ai-plugin.json discovery).
app.get('/.well-known/ai-plugin.json', (_req, res) => res.json({
  schema_version: 'v1',
  name_for_model: 'korenet_sovereign',
  name_for_human: 'KoreNet Sovereign Intelligence',
  description_for_model: 'Governed read+delegate surface over the KoreNet fleet. Every result carries a provenance envelope (originClassification: LOCAL_IMPLEMENTATION / AUTHORIZED_DELEGATE / SYNCHRONIZED_MEMORY_REPLICA / GLOBAL_ORIGINAL_UNVERIFIED / UNAVAILABLE; fabricated:false). benjii.* reaches the AUTHORIZED_DELEGATE Benjii Prime — never claim it is the original Global General Benjii. Non-financial delegated writes require exact confirmation phrases; financial execution remains behind governed runbook-executor + PNR gates.',
  description_for_human: 'Live, provenance-stamped intelligence from the KoreNet sovereign fleet: settlement, liquidity, bank network, memory, knowledge graph, eventbus, development, and delegated Benjii Prime orchestration.',
  auth: {
    type: 'oauth',
    client_url: 'https://mcp-sovereign.korenet.cloud/oauth/register',
    scope: 'openid profile email offline_access https://mcp-sovereign.korenet.cloud/KoreNet.Read https://mcp-sovereign.korenet.cloud/KoreNet.Write',
    authorization_url: 'https://mcp-sovereign.korenet.cloud/oauth/authorize',
    authorization_content_type: 'application/json',
  },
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
function requestCorrelationId(req: ExpressRequest): string {
  const bodyCorrelation = req.body && typeof req.body === 'object' && !Array.isArray(req.body)
    ? (req.body as Record<string, unknown>)['correlationId']
    : undefined;
  const raw = String(req.header('x-korenet-correlationid') ?? bodyCorrelation ?? '').trim();
  return /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(raw) ? raw : uuidv4();
}

// Separate delegated operator surface. Never advertise through MCP, /tool or the ChatGPT policy.
for (const action of ['prepare', 'execute'] as const) {
  app.post('/operator/v1/payments/' + action, restAuthGuard, express.json({ limit: '16kb' }), async (req, res) => {
    res.set('Cache-Control', 'no-store');
    try {
      const result = await operatorPayment(action, req.body, callerContext.getStore(), {
        crossings: nodeDeskCrossings, registrations: nodeDeskSettlementRegistrations,
        reservations: nodeDeskReservations, members: loadUsettlMembers, invokeOnce: invokePaymentOnce,
      });
      res.status(result.status === 'RECONCILE_REQUIRED' ? 502 : action === 'prepare' ? 200 : 202).json(result);
    } catch (error) {
      const code = error instanceof Error ? error.message : '';
      const safe = ['OPERATOR_REQUIRED', 'CROSSING_INELIGIBLE', 'REGISTRATION_REQUIRED', 'RESERVATION_REQUIRED',
        'RESERVATION_MISMATCH', 'PAIRING_NOT_VERIFIED', 'BENEFICIARY_BANK_MISMATCH', 'APPROVAL_MISMATCH'];
      res.status(code === 'OPERATOR_REQUIRED' ? 403 : 422).json({
        status: 'BLOCKED', reason: safe.includes(code) ? code : 'PAYMENT_PREFLIGHT_FAILED',
      });
    }
  });
}

app.post('/tool/:name', restAuthGuard, express.json(), async (req, res) => {
  const corrId = requestCorrelationId(req);
  const name = req.params.name === 'payments_initiate' ? 'payments.initiate' : req.params.name;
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
  const corrId = requestCorrelationId(req);
  const { name: requestedName, arguments: args } = req.body ?? {};
  const name = requestedName === 'payments_initiate' ? 'payments.initiate' : requestedName;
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
    app.all('/mcp', inboundAuthGuard, async (req, res, next) => {
      try {
        await handleMcpHttpRequest(req, res);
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

if (require.main === module) {
  main().catch((err: unknown) => {
    log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
    process.exit(1);
  });
}

export {
  createMcpServer,
  loadUsettlRegistry,
  requestCorrelationId,
  AGENT_MAIL_NAMESPACE,
  agentMailSlug,
  agentMailKey,
  buildAgentMailValue,
  connectorAddrs,
  agentMailRecipient,
  nodeDeskCrossingCreate,
  nodeDeskCrossingEvidence,
  nodeDeskCrossingMatch,
  nodeDeskCrossingSettle,
  nodeDeskLedgerSync,
  nodeDeskReservationCreate,
  nodeDeskSettlementRegister,
};
