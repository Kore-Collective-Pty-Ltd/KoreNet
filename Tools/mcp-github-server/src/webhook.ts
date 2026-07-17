/**
 * GitHub webhook helpers for KoreNet.
 *
 * Pure (no side effects, no HTTP, no Service Bus) so it can be unit tested
 * without a network. The index.ts entrypoint wires these helpers into the
 * express endpoint and the MCP tool registrations.
 *
 * GitHub webhook delivery contract:
 *   - Each webhook POST carries these headers:
 *       X-GitHub-Event       : event name (e.g. "push", "pull_request")
 *       X-GitHub-Delivery    : per-delivery UUID (use as correlationId)
 *       X-Hub-Signature-256  : "sha256=" + HMAC-SHA256(secret, raw body)
 *       X-GitHub-Hook-ID     : id of the webhook configuration that fired
 *   - Signature is computed over the RAW request body. Re-serializing the
 *     parsed JSON will not produce the same signature.
 *   - GitHub treats any 2xx response as success; non-2xx triggers retries.
 *
 * Refs:
 *   https://docs.github.com/en/webhooks/webhook-events-and-payloads
 *   https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries
 */

import { createHmac, timingSafeEqual } from 'node:crypto';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface GitHubWebhookHeaders {
  event: string;
  deliveryId: string;
  signature: string;
  hookId?: string;
  installationTargetType?: string;
  installationTargetId?: string;
}

export interface BusEnvelope {
  correlationId: string;
  source: 'mcp-github-server';
  topic: 'korenet-github-events';
  timestamp: string;
  event: string;
  deliveryId: string;
  action?: string;
  repository?: {
    fullName: string;
    private: boolean;
    defaultBranch: string;
  };
  sender?: {
    login: string;
    type: string;
  };
  installationId?: number;
  payload: Record<string, unknown>;
}

// ---------------------------------------------------------------------------
// Header extraction
// ---------------------------------------------------------------------------

function pickHeader(headers: Record<string, unknown>, name: string): string | undefined {
  // Express lower-cases all incoming header names. Look up the lower-cased
  // form first, then fall back to the canonical form for tests that pass a
  // hand-rolled object.
  const lower = name.toLowerCase();
  const raw = headers[lower] ?? headers[name];
  if (typeof raw === 'string' && raw.length > 0) return raw;
  if (Array.isArray(raw) && raw.length > 0 && typeof raw[0] === 'string') return raw[0];
  return undefined;
}

export function extractGitHubHeaders(
  headers: Record<string, unknown> | undefined
): GitHubWebhookHeaders | null {
  if (!headers) return null;
  const event = pickHeader(headers, 'x-github-event');
  const deliveryId = pickHeader(headers, 'x-github-delivery');
  const signature = pickHeader(headers, 'x-hub-signature-256');
  if (!event || !deliveryId || !signature) return null;
  return {
    event,
    deliveryId,
    signature,
    hookId: pickHeader(headers, 'x-github-hook-id'),
    installationTargetType: pickHeader(headers, 'x-github-hook-installation-target-type'),
    installationTargetId: pickHeader(headers, 'x-github-hook-installation-target-id'),
  };
}

// ---------------------------------------------------------------------------
// Signature verification
// ---------------------------------------------------------------------------

/**
 * Constant-time verify of an `X-Hub-Signature-256` header against the raw
 * request body using the shared webhook secret.
 *
 * Returns true only if:
 *   - The signature header has the `sha256=` prefix.
 *   - The hex digest is the correct length (64 chars).
 *   - The bytes match the HMAC of the raw body with the secret.
 *
 * Length-mismatched signatures are rejected without doing the HMAC compare,
 * but the same kind of work (a self-compare) is performed so we don't leak
 * length via timing.
 */
export function verifyGitHubSignature(
  signatureHeader: string | undefined,
  rawBody: Buffer | string,
  secret: string
): boolean {
  if (typeof signatureHeader !== 'string' || !signatureHeader.startsWith('sha256=')) {
    return false;
  }
  if (typeof secret !== 'string' || secret.length === 0) {
    return false;
  }
  const provided = signatureHeader.slice('sha256='.length);
  // SHA-256 hex digest is always 64 chars.
  if (provided.length !== 64) {
    return false;
  }
  const body = typeof rawBody === 'string' ? Buffer.from(rawBody, 'utf8') : rawBody;
  const expected = createHmac('sha256', secret).update(body).digest('hex');
  const a = Buffer.from(provided, 'utf8');
  const b = Buffer.from(expected, 'utf8');
  if (a.length !== b.length) {
    timingSafeEqual(a, a);
    return false;
  }
  return timingSafeEqual(a, b);
}

// ---------------------------------------------------------------------------
// Event allow / deny
// ---------------------------------------------------------------------------

/**
 * Events we accept for fan-out onto the bus. `ping` is the initial hook
 * registration handshake and is acknowledged but NOT republished (it carries
 * no actionable payload). Anything else is rejected at 422 so an
 * over-permissioned hook can't smuggle arbitrary types onto the bus.
 */
export const ALLOWED_EVENTS: ReadonlySet<string> = new Set([
  'push',
  'pull_request',
  'pull_request_review',
  'pull_request_review_comment',
  'issues',
  'issue_comment',
  'check_run',
  'check_suite',
  'workflow_run',
  'workflow_job',
  'release',
  'deployment',
  'deployment_status',
  'status',
  'create',
  'delete',
  'repository',
]);

export function isAllowedEvent(event: string): boolean {
  return ALLOWED_EVENTS.has(event);
}

// ---------------------------------------------------------------------------
// Envelope construction
// ---------------------------------------------------------------------------

interface GitHubRepoPayloadShape {
  full_name?: unknown;
  private?: unknown;
  default_branch?: unknown;
}

interface GitHubSenderPayloadShape {
  login?: unknown;
  type?: unknown;
}

interface GitHubInstallationPayloadShape {
  id?: unknown;
}

interface GitHubPayloadShape {
  action?: unknown;
  repository?: GitHubRepoPayloadShape;
  sender?: GitHubSenderPayloadShape;
  installation?: GitHubInstallationPayloadShape;
}

export function buildBusEnvelope(
  event: string,
  deliveryId: string,
  payload: Record<string, unknown>,
  now: Date = new Date()
): BusEnvelope {
  const p = payload as GitHubPayloadShape;
  const env: BusEnvelope = {
    correlationId: deliveryId,
    source: 'mcp-github-server',
    topic: 'korenet-github-events',
    timestamp: now.toISOString(),
    event,
    deliveryId,
    payload,
  };
  if (typeof p.action === 'string') {
    env.action = p.action;
  }
  if (p.repository && typeof p.repository.full_name === 'string') {
    env.repository = {
      fullName: p.repository.full_name,
      private: p.repository.private === true,
      defaultBranch:
        typeof p.repository.default_branch === 'string' ? p.repository.default_branch : '',
    };
  }
  if (p.sender && typeof p.sender.login === 'string') {
    env.sender = {
      login: p.sender.login,
      type: typeof p.sender.type === 'string' ? p.sender.type : '',
    };
  }
  if (p.installation && typeof p.installation.id === 'number') {
    env.installationId = p.installation.id;
  }
  return env;
}
