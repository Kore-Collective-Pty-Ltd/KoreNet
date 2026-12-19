/**
 * KoreNet MCP Sovereign Signing Server — quantum-resistant hybrid identity.
 *
 * The signing + identity layer (#7 quantum-safe MCP encryption posture, #9
 * hybrid signature gate, #51 quantum-resistant cryptography posture, #52
 * multi-signature mesh identity). Produces and verifies HYBRID signature
 * envelopes over canonicalized payloads:
 *
 *   - LICK: HMAC-SHA256 (the fleet-standard LICK signature) with timestamp + nonce
 *   - Ed25519: EdDSA asymmetric signature (strong classical)
 *
 * The envelope carries an explicit `algorithms` list and a `pqcReady` flag so a
 * post-quantum scheme (ML-DSA / Dilithium) can be added as a THIRD signature
 * without changing the wire contract — hybrid verification requires ALL present
 * algorithms to validate (defence in depth against any single-scheme break).
 *
 * GOVERNANCE (MACHINE LAW): signing/verification of identity + integrity only —
 * NO financial execution. Keys are ALWAYS sourced from Key Vault-backed
 * environment (CSI driver / Workload Identity) and NEVER inlined. Fails closed
 * if a required key is missing. Anti-replay: timestamp skew window + in-process
 * nonce cache. Every operation emits an event.
 *
 * This server holds NO database.
 */

import { createPrivateKey, createPublicKey, randomBytes, createHash } from 'node:crypto';
import type { KeyObject } from 'node:crypto';
import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult';
import { pkiGetIssuerIdentity, pkiIssueClientCertificate } from './pki-issuer';
import { postApprovalErrorAlert } from './approval-alerts';
import { publishApprovalAuditEvent } from './approval-audit';
import { approvalCapability, approvalKey, createRuntimeAuthenticator, loadApprovalPolicy } from './approval-runtime';
import { ApprovalSigningError, RunbookApprovalSigner } from './approval-signer';
import { requestAuthorization, runWithRequestAuthorization } from './request-auth-context';
import {
  canonicalize,
  signingBase,
  assertWithinSkew,
  hmacSignHex,
  hmacVerifyHex,
  edSignBase64,
  edVerifyBase64,
  NonceCache,
} from './crypto-core';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-sovereign-signing-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-vault-errors'; // auth/signing errors route to the vault topic
const SIGN_EVENT_TOPIC = process.env['SIGN_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

// Keys are Key Vault-backed (CSI driver / Workload Identity injects them into
// the environment). They are NEVER hardcoded. Absent key => fail-closed.
const LICK_HMAC_KEY_RAW = process.env['LICK_HMAC_KEY'] ?? process.env['KORE_LICK_KEY'];
const LICK_KEY_ENCODING = (process.env['LICK_HMAC_KEY_ENCODING'] ?? 'utf8') as BufferEncoding;
const ED25519_PRIVATE_KEY_PEM = process.env['SIGNING_ED25519_PRIVATE_KEY_PEM'];
const KEY_ID_ENV = process.env['SIGNING_KEY_ID'];

const MAX_SKEW_SECONDS = parseInt(process.env['SIGNING_MAX_SKEW_SECONDS'] ?? '300', 10);
const NONCE_CACHE_MAX = parseInt(process.env['SIGNING_NONCE_CACHE_MAX'] ?? '100000', 10);

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (serviceBusClient) {
    const sender = serviceBusClient.createSender(ERROR_TOPIC);
    try { await sender.sendMessages({ body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'vault' }, context }, contentType: 'application/json', correlationId, applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode } }); }
    catch (err: unknown) { log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) }); }
    finally { await sender.close(); }
  }
  const teamsWebhookUrl = process.env['SIGNING_APPROVAL_TEAMS_WEBHOOK_URL'];
  if (teamsWebhookUrl) {
    try { await postApprovalErrorAlert(teamsWebhookUrl, { correlationId, errorCode, message }); }
    catch (err: unknown) { log(correlationId, 'HIGH', 'Teams error notification failed', { errorCode, message: err instanceof Error ? err.message : String(err) }); }
  }
}

async function createApprovalSigner(): Promise<RunbookApprovalSigner> {
  const capability = await approvalCapability(process.env);
  if (capability.state === 'disabled') throw new ApprovalSigningError('APPROVAL_CAPABILITY_DISABLED');
  if (capability.state !== 'configured') throw new ApprovalSigningError('APPROVAL_CAPABILITY_NOT_READY');
  return new RunbookApprovalSigner({
    authenticate: createRuntimeAuthenticator(process.env),
    loadPolicy: () => loadApprovalPolicy(process.env),
    key: keyId => approvalKey(keyId, credential),
    audit: event => publishApprovalAuditEvent(serviceBusClient, SIGN_EVENT_TOPIC, event, SERVICE_NAME),
  });
}

async function publishSignEvent(evt: { eventType: string; correlationId: string; causationId?: string; keyId: string; detail?: Record<string, unknown> }): Promise<void> {
  if (!serviceBusClient || !SIGN_EVENT_TOPIC) return;
  const sender = serviceBusClient.createSender(SIGN_EVENT_TOPIC);
  try { await sender.sendMessages({ body: { eventType: evt.eventType, correlationId: evt.correlationId, causationId: evt.causationId ?? evt.correlationId, timestampUtc: new Date().toISOString(), source: SERVICE_NAME, keyId: evt.keyId, detail: evt.detail ?? {} }, contentType: 'application/json', correlationId: evt.correlationId, applicationProperties: { eventType: evt.eventType, source: SERVICE_NAME } }); }
  catch (err: unknown) { await routeError(evt.correlationId, 'SIGN_EVENT_PUBLISH_FAILED', `sign event publish failed: ${err instanceof Error ? err.message : String(err)}`, { eventType: evt.eventType }); }
  finally { await sender.close(); }
}

// ---------------------------------------------------------------------------
// Key material (Key Vault-backed env; fail-closed if absent)
// ---------------------------------------------------------------------------

let hmacKey: Buffer | undefined;
let edPrivateKey: KeyObject | undefined;
let edPublicKey: KeyObject | undefined;
let keyId: string | undefined;

function hmacConfigured(): boolean { return Boolean(LICK_HMAC_KEY_RAW); }
function edConfigured(): boolean { return Boolean(ED25519_PRIVATE_KEY_PEM); }

function getHmacKey(): Buffer {
  if (hmacKey) return hmacKey;
  if (!LICK_HMAC_KEY_RAW) throw new Error('LICK HMAC key not configured (fail-closed): set LICK_HMAC_KEY (Key Vault-backed) — never inline');
  hmacKey = Buffer.from(LICK_HMAC_KEY_RAW, LICK_KEY_ENCODING);
  if (hmacKey.length < 16) throw new Error('LICK HMAC key too short: require >= 16 bytes of key material');
  return hmacKey;
}

function getEdKeys(): { priv: KeyObject; pub: KeyObject; keyId: string } {
  if (edPrivateKey && edPublicKey && keyId) return { priv: edPrivateKey, pub: edPublicKey, keyId };
  if (!ED25519_PRIVATE_KEY_PEM) throw new Error('Ed25519 signing key not configured (fail-closed): set SIGNING_ED25519_PRIVATE_KEY_PEM (Key Vault-backed) — never inline');
  edPrivateKey = createPrivateKey({ key: ED25519_PRIVATE_KEY_PEM, format: 'pem' });
  if (edPrivateKey.asymmetricKeyType !== 'ed25519') throw new Error(`Signing key must be ed25519, got ${edPrivateKey.asymmetricKeyType}`);
  edPublicKey = createPublicKey(edPrivateKey);
  // Deterministic key id: sha256 of the DER-encoded public key (or override).
  const spki = edPublicKey.export({ type: 'spki', format: 'der' });
  keyId = KEY_ID_ENV ?? `ed25519:${createHash('sha256').update(spki).digest('hex').slice(0, 32)}`;
  return { priv: edPrivateKey, pub: edPublicKey, keyId };
}

// ---------------------------------------------------------------------------
// Canonicalization + anti-replay
// ---------------------------------------------------------------------------

/** Deterministic JSON: object keys sorted recursively so signer and verifier
 * always hash byte-identical input regardless of key ordering. */
// Anti-replay nonce cache backed by the shared crypto-core implementation.
const nonceCache = new NonceCache(NONCE_CACHE_MAX, MAX_SKEW_SECONDS * 1000);
function rememberNonce(nonce: string): boolean {
  return nonceCache.remember(nonce);
}

function checkSkew(timestamp: string): void {
  assertWithinSkew(timestamp, MAX_SKEW_SECONDS);
}

function hmacSign(base: string): string {
  return hmacSignHex(getHmacKey(), base);
}
function hmacVerify(base: string, sigHex: string): boolean {
  return hmacVerifyHex(getHmacKey(), base, sigHex);
}

function describeError(err: unknown): { message: string } { return { message: err instanceof Error ? err.message : String(err) }; }

async function sTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
  try { const data = await op(); log(correlationId, 'LOW', tool, context); return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] }; }
  catch (err: unknown) { const { message } = describeError(err); await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { context }); return createToolFailureResult(tool, correlationId, { context }, err); }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

export function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);

  // -- sign_getAlgorithms + identity (READ) ----------------------------------
  tool(
    'sign_getIdentity',
    'Return the signing identity: available algorithms, whether the LICK HMAC and Ed25519 keys are configured, the Ed25519 public key (PEM) + keyId, and PQC readiness. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sTool('sign_getIdentity', corrId, async () => {
        const algorithms: string[] = [];
        if (hmacConfigured()) algorithms.push('HMAC-SHA256');
        if (edConfigured()) algorithms.push('Ed25519');
        const approval = await approvalCapability(process.env);
        if (approval.configured) algorithms.push('RS256');
        let publicKeyPem: string | null = null; let kid: string | null = null;
        if (edConfigured()) { const k = getEdKeys(); publicKeyPem = k.pub.export({ type: 'spki', format: 'pem' }).toString(); kid = k.keyId; }
        return { correlationId: corrId, algorithms, lickConfigured: hmacConfigured(), ed25519Configured: edConfigured(), keyId: kid, ed25519PublicKeyPem: publicKeyPem, runbookApproval: approval, pqcReady: true, pqcAlgorithmSlot: 'ML-DSA-65', maxSkewSeconds: MAX_SKEW_SECONDS };
      });
    }
  );

  // -- sign_lick: LICK HMAC-SHA256 signature (compute) -----------------------
  tool(
    'sign_lick',
    'Produce a LICK HMAC-SHA256 signature over a canonicalized payload bound to a timestamp + nonce. Returns the X-Kore-LICK-Signature/Timestamp/Nonce header trio. WRITE (signing op, no persistence).',
    { payload: z.record(z.unknown()), timestamp: z.string().optional(), nonce: z.string().max(256).optional(), correlationId: z.string().uuid().optional() },
    async ({ payload, timestamp, nonce, correlationId }: { payload: Record<string, unknown>; timestamp?: string; nonce?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sTool('sign_lick', corrId, async () => {
        const ts = timestamp ?? new Date().toISOString();
        checkSkew(ts);
        const nc = nonce ?? randomBytes(16).toString('hex');
        const canonical = canonicalize(payload);
        const signature = hmacSign(signingBase(canonical, ts, nc));
        await publishSignEvent({ eventType: 'LICK_SIGNED', correlationId: corrId, keyId: 'lick-hmac', detail: {} });
        return { correlationId: corrId, algorithm: 'HMAC-SHA256', headers: { 'X-Kore-LICK-Signature': signature, 'X-Kore-LICK-Timestamp': ts, 'X-Kore-LICK-Nonce': nc } };
      });
    }
  );

  // -- verify_lick: verify a LICK signature (compute) ------------------------
  tool(
    'verify_lick',
    'Verify a LICK HMAC-SHA256 signature over a payload given the signature, timestamp and nonce. Enforces timestamp skew and in-process nonce replay rejection. Constant-time comparison. READ-ONLY.',
    { payload: z.record(z.unknown()), signature: z.string().min(1), timestamp: z.string().min(1), nonce: z.string().min(1).max(256), enforceNonceReplay: z.boolean().default(true), correlationId: z.string().uuid().optional() },
    async ({ payload, signature, timestamp, nonce, enforceNonceReplay, correlationId }: { payload: Record<string, unknown>; signature: string; timestamp: string; nonce: string; enforceNonceReplay: boolean; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sTool('verify_lick', corrId, async () => {
        checkSkew(timestamp);
        const canonical = canonicalize(payload);
        const valid = hmacVerify(signingBase(canonical, timestamp, nonce), signature);
        let replay = false;
        if (valid && enforceNonceReplay) replay = !rememberNonce(`lick:${nonce}`);
        const ok = valid && !replay;
        if (!ok) await routeError(corrId, 'LICK_VERIFY_FAILED', `LICK verification failed`, { valid, replay });
        return { correlationId: corrId, valid, replayDetected: replay, verified: ok };
      });
    }
  );

  // -- sign_hybrid: HMAC + Ed25519 hybrid envelope (compute) -----------------
  tool(
    'sign_hybrid',
    'Produce a HYBRID signature envelope over a canonicalized payload: LICK HMAC-SHA256 AND Ed25519, bound to timestamp + nonce. Requires both keys configured. The envelope lists all algorithms and is PQC-pluggable. WRITE (signing op).',
    { payload: z.record(z.unknown()), timestamp: z.string().optional(), nonce: z.string().max(256).optional(), correlationId: z.string().uuid().optional() },
    async ({ payload, timestamp, nonce, correlationId }: { payload: Record<string, unknown>; timestamp?: string; nonce?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sTool('sign_hybrid', corrId, async () => {
        const { priv, keyId: kid } = getEdKeys(); // fail-closed if Ed25519 absent
        const ts = timestamp ?? new Date().toISOString();
        checkSkew(ts);
        const nc = nonce ?? randomBytes(16).toString('hex');
        const canonical = canonicalize(payload);
        const base = signingBase(canonical, ts, nc);
        const hmac = hmacSign(base);
        const edSignature = edSignBase64(priv, base);
        await publishSignEvent({ eventType: 'HYBRID_SIGNED', correlationId: corrId, keyId: kid, detail: {} });
        return {
          correlationId: corrId,
          envelope: {
            algorithms: ['HMAC-SHA256', 'Ed25519'],
            keyId: kid,
            timestamp: ts,
            nonce: nc,
            signatures: { 'HMAC-SHA256': hmac, Ed25519: edSignature },
            pqcReady: true,
            pqcAlgorithmSlot: 'ML-DSA-65',
          },
        };
      });
    }
  );

  // -- verify_hybrid: verify all present signatures (compute) ----------------
  tool(
    'verify_hybrid',
    'Verify a HYBRID signature envelope: EVERY listed algorithm must validate (defence in depth). Enforces timestamp skew and in-process nonce replay rejection. READ-ONLY.',
    { payload: z.record(z.unknown()), envelope: z.object({ algorithms: z.array(z.string()).min(1), timestamp: z.string().min(1), nonce: z.string().min(1).max(256), signatures: z.record(z.string()) }), enforceNonceReplay: z.boolean().default(true), correlationId: z.string().uuid().optional() },
    async ({ payload, envelope, enforceNonceReplay, correlationId }: { payload: Record<string, unknown>; envelope: { algorithms: string[]; timestamp: string; nonce: string; signatures: Record<string, string> }; enforceNonceReplay: boolean; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sTool('verify_hybrid', corrId, async () => {
        checkSkew(envelope.timestamp);
        const canonical = canonicalize(payload);
        const base = signingBase(canonical, envelope.timestamp, envelope.nonce);
        const results: Record<string, boolean> = {};
        for (const algo of envelope.algorithms) {
          const sig = envelope.signatures[algo];
          if (!sig) { results[algo] = false; continue; }
          if (algo === 'HMAC-SHA256') results[algo] = hmacVerify(base, sig);
          else if (algo === 'Ed25519') {
            const { pub } = getEdKeys();
            results[algo] = edVerifyBase64(pub, base, sig);
          } else throw new Error(`Unsupported algorithm '${algo}' in envelope`);
        }
        const allValid = envelope.algorithms.length > 0 && envelope.algorithms.every((a) => results[a]);
        let replay = false;
        if (allValid && enforceNonceReplay) replay = !rememberNonce(`hybrid:${envelope.nonce}`);
        const ok = allValid && !replay;
        if (!ok) await routeError(corrId, 'HYBRID_VERIFY_FAILED', `Hybrid verification failed`, { results, replay });
        return { correlationId: corrId, perAlgorithm: results, allValid, replayDetected: replay, verified: ok };
      });
    }
  );

  tool(
    'sign_runbookApproval',
    'Produce an RS256 runbook-approval envelope bound to the verified delegated HTTP caller, exactly one reviewed authority binding, an allowlisted runbook, the exact canonical parameter hash, correlation ID and a short expiry. The service signs through a versioned Key Vault key and audits before release. It never executes the runbook and never accepts caller-selected authority, key, nonce, source channel or timestamp. WRITE (signing op; no execution).',
    {
      runbookId: z.string().regex(/^RB-[A-Z0-9][A-Z0-9-]*$/),
      correlationId: z.string().uuid(),
      parameters: z.record(z.unknown()),
      parametersSha256: z.string().regex(/^[a-f0-9]{64}$/),
      lifetimeSeconds: z.number().int().min(1).max(300).optional(),
    },
    async ({ runbookId, correlationId, parameters, parametersSha256, lifetimeSeconds }: { runbookId: string; correlationId: string; parameters: Record<string, unknown>; parametersSha256: string; lifetimeSeconds?: number }, extra: unknown) => {
      return sTool('sign_runbookApproval', correlationId, async () => {
        const signer = await createApprovalSigner();
        return signer.sign({ runbookId, correlationId, parameters, parametersSha256, lifetimeSeconds }, requestAuthorization(extra));
      }, { runbookId });
    }
  );

  // -- pki_getIssuerIdentity + pki_issueClientCertificate (X.509 CA signing) -
  tool(
    'pki_getIssuerIdentity',
    'Return the configured X.509 issuing-CA identity: subject, issuer, SHA-256 fingerprint, Subject Key Identifier, expiry, and whether the expected-SKI guard matches. READ-ONLY — never returns key material.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sTool('pki_getIssuerIdentity', corrId, async () => {
        const identity = await pkiGetIssuerIdentity();
        return { correlationId: corrId, ...identity };
      });
    }
  );

  tool(
    'pki_issueClientCertificate',
    'Sign a supplied PEM CSR into a leaf client certificate off the configured issuing CA. DRY-RUN by default (validates the CSR and reports the plan); pass dryRun=false to sign. Requires PKI_ISSUER_ENABLED=true, CA cert+key file paths, and a matching PKI_ISSUER_EXPECTED_CA_SKI guard. Returns the public certificate PEM + SHA-256 only — never private-key material. SECURITY/INFRASTRUCTURE only; no financial execution.',
    {
      csrPem: z.string().min(1),
      days: z.number().int().min(1).max(4000).optional(),
      dryRun: z.boolean().default(true),
      correlationId: z.string().uuid().optional(),
    },
    async ({ csrPem, days, dryRun, correlationId }: { csrPem: string; days?: number; dryRun: boolean; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sTool('pki_issueClientCertificate', corrId, async () => {
        const result = await pkiIssueClientCertificate(csrPem, { days, dryRun });
        await publishSignEvent({ eventType: dryRun ? 'PKI_CSR_VALIDATED' : 'PKI_CERT_ISSUED', correlationId: corrId, keyId: 'pki-issuer', detail: { subject: result.csrSubject, sha256: result.issued?.sha256 } });
        return { correlationId: corrId, ...result };
      });
    }
  );

  return mcpServer;
}

// ---------------------------------------------------------------------------
// Transport + health
// ---------------------------------------------------------------------------

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) return body.some(isInitializeRequestBody);
  if (body === null || typeof body !== 'object') return false;
  return (body as { method?: unknown }).method === 'initialize';
}

async function handleMcpHttpRequest(sessions: Map<string, StatefulMcpSession>, req: Request, res: Response): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;
  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) { res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null }); return; }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: () => uuidv4(), onsessioninitialized: (id) => { sessions.set(id, { server, transport }); }, onsessionclosed: (id) => { sessions.delete(id); } });
    transport.onclose = () => { if (transport.sessionId) sessions.delete(transport.sessionId); };
    session = { server, transport };
    try { await server.connect(transport); }
    catch { sessions.delete(transport.sessionId ?? ''); await transport.close().catch(() => undefined); res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error: transport connect failed' }, id: null }); return; }
  } else { res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null }); return; }
  await runWithRequestAuthorization(req.header('authorization'), () => session.transport.handleRequest(req, res, req.body));
}

export const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, lickConfigured: hmacConfigured(), ed25519Configured: edConfigured(), timestamp: new Date().toISOString() }));

app.get('/approval/readyz', async (_req, res) => {
  const approval = await approvalCapability(process.env);
  if (approval.state !== 'configured') {
    return res.status(503).json({ status: 'not ready', service: SERVICE_NAME, runbookApproval: approval });
  }
  return res.status(200).json({ status: 'ready', service: SERVICE_NAME, runbookApproval: approval });
});

// Readiness requires at least one signing key configured (fail-closed).
app.get('/readyz', async (_req, res) => {
  if (!hmacConfigured() && !edConfigured()) return res.status(503).json({ status: 'not ready', reason: 'no signing key configured (LICK_HMAC_KEY or SIGNING_ED25519_PRIVATE_KEY_PEM)' });
  try {
    if (hmacConfigured()) getHmacKey();
    if (edConfigured()) getEdKeys();
    let approval: Awaited<ReturnType<typeof approvalCapability>> | undefined;
    if (process.env['SIGNING_APPROVAL_ENABLED'] === 'true') {
      approval = await approvalCapability(process.env);
      if (approval.state !== 'configured') return res.status(503).json({ status: 'not ready', reason: 'runbook approval configuration is enabled but invalid', runbookApproval: approval });
    }
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, ...(approval ? { runbookApproval: approval } : {}) });
  } catch (err: unknown) {
    return res.status(503).json({ status: 'not ready', reason: err instanceof Error ? err.message : String(err) });
  }
});

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json({ limit: process.env['MCP_JSON_LIMIT'] ?? '4mb' }));
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => { try { await handleMcpHttpRequest(sessions, req, res); } catch (err: unknown) { next(err); } });
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`));
  log('startup', 'LOW', `${SERVICE_NAME} started (lick=${hmacConfigured()}, ed25519=${edConfigured()})`);
}

if (require.main === module) {
  main().catch((err: unknown) => { log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`); process.exit(1); });
}
