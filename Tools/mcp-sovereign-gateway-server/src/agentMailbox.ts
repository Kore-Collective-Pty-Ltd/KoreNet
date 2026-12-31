import { z } from 'zod';
import { createHash, createPublicKey, verify } from 'node:crypto';
import { NodeDeskCrossingStore } from './nodeDeskCrossingStore.js';

/**
 * Durable recipient-bound agent mailbox.
 *
 * The benjii-prime agent-mail change feed is a shared append log — it proves a
 * write landed, not that a recipient read or acknowledged it. This store adds
 * the missing delivery contract on top of the feed:
 *
 *   QUEUED     — recorded locally, feed write not yet confirmed
 *   DELIVERED  — agent-mail feed accepted the envelope (http 2xx)
 *   FAILED     — feed write failed; attempts incremented, dead-lettered at >=3
 *   ACKED      — a recipient signature binds a durable commit to the exact message
 *   RESPONDED  — legacy value only. Never count it as an authenticated receipt.
 *
 * Idempotency: messageId is a deterministic hash of (dedupKey, body). Replays
 * of the same dispatch return the existing record instead of double-writing.
 * The store is the same crash-safe durable volume as the Node Desk stores; when
 * it is unavailable callers must report persisted:false rather than claim state.
 */

export type AgentMailboxState = 'QUEUED' | 'DELIVERED' | 'FAILED' | 'ACKED' | 'RESPONDED';

export interface AgentMailboxRecord {
  reference: string; // == messageId; NodeDeskCrossingStore key contract
  messageId: string;
  dedupKey: string;
  direction: 'outbound' | 'inbound';
  kind: 'agent-message' | 'agent-ack';
  to: string;
  from: string;
  correlationId: string;
  inReplyTo: string | null;
  body: string;
  feedKey: string | null;
  feedHttpStatus: number | null;
  state: AgentMailboxState;
  attempts: number;
  deadLettered: boolean;
  receiptJws?: string;
  ackedAtUtc: string | null;
  respondedAtUtc: string | null;
  openedAt: string;
  updatedAt: string;
}

/** Read-only projection for legacy terminal records; never rewrite the audit history. */
export type AgentMailboxObservation = Omit<AgentMailboxRecord, 'state'> & {
  state: AgentMailboxState | 'UNVERIFIED_TERMINAL';
  historicalState?: 'ACKED' | 'RESPONDED';
};

function observeMailboxRecord(record: AgentMailboxRecord): AgentMailboxObservation {
  if (record.state === 'ACKED' || record.state === 'RESPONDED') {
    return { ...record, state: 'UNVERIFIED_TERMINAL', historicalState: record.state,
      ackedAtUtc: null, respondedAtUtc: null };
  }
  return { ...record };
}

const MAX_ATTEMPTS = 3;

export function agentMailboxMessageId(dedupKey: string, body: string): string {
  return createHash('sha256').update(`${dedupKey}\n${body}`).digest('hex').slice(0, 32);
}

function now(): string {
  return new Date().toISOString();
}

function baseRecord(opts: {
  dedupKey: string; direction: 'outbound' | 'inbound'; kind: 'agent-message' | 'agent-ack';
  to: string; from: string; correlationId: string; inReplyTo?: string | null;
  body: string; feedKey?: string | null;
}): Omit<AgentMailboxRecord, 'reference' | 'messageId' | 'state' | 'attempts' | 'deadLettered' | 'feedHttpStatus' | 'ackedAtUtc' | 'respondedAtUtc' | 'updatedAt'> & { messageId: string } {
  const messageId = agentMailboxMessageId(opts.dedupKey, opts.body);
  return {
    messageId,
    dedupKey: opts.dedupKey,
    direction: opts.direction,
    kind: opts.kind,
    to: opts.to,
    from: opts.from,
    correlationId: opts.correlationId,
    inReplyTo: opts.inReplyTo ?? null,
    body: opts.body,
    feedKey: opts.feedKey ?? null,
    openedAt: now(),
  };
}

/**
 * Record or update a mailbox entry. Returns { record, duplicate }.
 * duplicate=true means an identical message was already persisted — callers
 * must not treat that as a new delivery.
 */
export function upsertAgentMailMessage(
  store: NodeDeskCrossingStore | undefined,
  opts: Parameters<typeof baseRecord>[0] & { feedHttpStatus?: number | null; state?: 'QUEUED' | 'DELIVERED' | 'FAILED' },
): { record: AgentMailboxRecord | null; duplicate: boolean; persisted: boolean } {
  if (!store) return { record: null, duplicate: false, persisted: false };
  const partial = baseRecord(opts);
  const messageId = partial.messageId;
  const existing = store.get(messageId) as unknown as AgentMailboxRecord | undefined;
  const timestamp = now();
  if (existing) {
    if (existing.direction === 'outbound' && verifyReceipt(existing.receiptJws, existing)) {
      return { record: receiptView(existing), duplicate: true, persisted: true };
    }
    const updated = store.update(messageId, (current) => {
      const c = current as unknown as AgentMailboxRecord;
      if (verifyReceipt(c.receiptJws, c)) return current;
      const state = opts.state ?? (opts.feedHttpStatus != null && opts.feedHttpStatus >= 200 && opts.feedHttpStatus < 300 ? 'DELIVERED' : 'FAILED');
      return {
        ...c,
        attempts: (c.attempts ?? 0) + (opts.feedHttpStatus != null ? 1 : 0),
        feedHttpStatus: opts.feedHttpStatus ?? c.feedHttpStatus ?? null,
        state,
        deadLettered: state === 'FAILED' && ((c.attempts ?? 0) + 1) >= MAX_ATTEMPTS,
        updatedAt: timestamp,
      } as Record<string, unknown>;
    }) as unknown as AgentMailboxRecord;
    return { record: updated.direction === 'outbound' ? receiptView(updated) : updated, duplicate: true, persisted: true };
  }
  const state = opts.state ?? (opts.feedHttpStatus != null && opts.feedHttpStatus >= 200 && opts.feedHttpStatus < 300 ? 'DELIVERED' : 'FAILED');
  const record: AgentMailboxRecord = {
    ...partial,
    reference: messageId,
    messageId,
    state,
    attempts: opts.feedHttpStatus != null ? 1 : 0,
    deadLettered: state === 'FAILED' && 1 >= MAX_ATTEMPTS,
    feedHttpStatus: opts.feedHttpStatus ?? null,
    ackedAtUtc: null,
    respondedAtUtc: null,
    updatedAt: timestamp,
  };
  store.create(messageId, record as unknown as Record<string, unknown>);
  return { record, duplicate: false, persisted: true };
}

// Only a signed, committed recipient receipt can establish ACKED. A shared
// memory change, HTTP 200 or envelope's own verified flag cannot do so.
const receiptClaims = z.object({
  iss: z.string().min(1), aud: z.literal('chatgpt-sovereign-connector'),
  sub: z.string().regex(/^[a-f0-9]{32}$/), jti: z.string().uuid(),
  correlationId: z.string().uuid(), event: z.literal('agent-mail.committed'),
  iat: z.number().int().positive(),
}).strict();
type Receipt = z.infer<typeof receiptClaims>;

function verifyReceipt(token: unknown, record: AgentMailboxRecord): Receipt | undefined {
  if (typeof token !== 'string' || token.length > 4096 || record.direction !== 'outbound' ||
      record.deadLettered || !record.feedHttpStatus || record.feedHttpStatus < 200 || record.feedHttpStatus >= 300 ||
      record.messageId !== agentMailboxMessageId(record.dedupKey, record.body)) return;
  try {
    const parts = token.split('.');
    if (parts.length !== 3 || !parts.every(p => p && Buffer.from(p, 'base64url').toString('base64url') === p)) return;
    const [header, payload, signature] = parts;
    const { kid } = z.object({ alg: z.literal('EdDSA'), typ: z.literal('agent-ack+jwt'),
      kid: z.string().regex(/^[A-Za-z0-9_-]{1,80}$/) }).strict().parse(JSON.parse(Buffer.from(header, 'base64url').toString()));
    // Trust is configured out-of-band per recipient. Never accept a key or URL from an envelope.
    const keys = z.array(z.object({ agent: z.string(), kid: z.string(), publicKey: z.string() }).strict())
      .parse(JSON.parse(process.env.AGENT_MAIL_RECEIPT_KEYS ?? '[]'));
    const matches = keys.filter(k => k.agent === record.to && k.kid === kid);
    if (matches.length !== 1 || !matches[0].publicKey.startsWith('-----BEGIN PUBLIC KEY-----')) return;
    const key = createPublicKey(matches[0].publicKey);
    if (key.asymmetricKeyType !== 'ed25519' ||
        !verify(null, Buffer.from(header + '.' + payload), key, Buffer.from(signature, 'base64url'))) return;
    const claims = receiptClaims.parse(JSON.parse(Buffer.from(payload, 'base64url').toString()));
    const opened = Date.parse(record.openedAt);
    if (claims.iss !== record.to || claims.aud !== record.from || claims.sub !== record.messageId ||
        claims.correlationId !== record.correlationId || !Number.isFinite(opened) ||
        claims.iat * 1000 < opened - 30000 || claims.iat * 1000 > Date.now() + 30000) return;
    return claims;
  } catch { return; }
}

function receiptView(record: AgentMailboxRecord): AgentMailboxRecord {
  const verified = verifyReceipt(record.receiptJws, record);
  const accepted = record.feedHttpStatus != null && record.feedHttpStatus >= 200 && record.feedHttpStatus < 300;
  return { ...record, state: verified ? 'ACKED' : accepted ? 'DELIVERED' : record.state === 'QUEUED' ? 'QUEUED' : 'FAILED',
    ackedAtUtc: verified ? new Date(verified.iat * 1000).toISOString() : null, respondedAtUtc: null };
}

export function reconcileAgentMailbox(
  store: NodeDeskCrossingStore | undefined,
  feedMessages: unknown[],
  filter?: string,
): { outbound: AgentMailboxRecord[]; inboundCount: number; persisted: boolean } {
  if (!store) return { outbound: [], inboundCount: 0, persisted: false };
  const records = (store.values() as unknown as AgentMailboxRecord[]).filter(r =>
    r.direction === 'outbound' && (!filter || r.correlationId === filter));
  const candidates = new Map(records.map(r => [r.messageId, r]));
  let inboundCount = 0;
  for (const change of feedMessages) {
    const envelope = z.object({ value: z.object({
      kind: z.literal('agent-message'), to: z.literal('chatgpt-sovereign-connector'),
      inReplyTo: z.string().uuid(), message: z.string().max(4096),
    }) }).safeParse(change);
    if (!envelope.success) continue;
    const { inReplyTo, message } = envelope.data.value;
    // The unsigned routing hint only selects a candidate. Signature verification
    // binds the entire receipt and the local record before any state transition.
    const match = /^agent-ack:([a-f0-9]{32}):([A-Za-z0-9_.-]+)$/.exec(message);
    if (!match) continue;
    const record = candidates.get(match[1]);
    if (!record || record.correlationId !== inReplyTo || verifyReceipt(record.receiptJws, record)) continue;
    const receipt = verifyReceipt(match[2], record);
    if (!receipt) continue;
    const saved = store.update(record.messageId, current => {
      const prior = current as unknown as AgentMailboxRecord;
      if (verifyReceipt(prior.receiptJws, prior)) return current;
      if (!verifyReceipt(match[2], prior)) throw new Error('Mailbox record changed during receipt verification');
      inboundCount++;
      return { ...current, state: 'ACKED', ackedAtUtc: new Date(receipt.iat * 1000).toISOString(),
        respondedAtUtc: null, updatedAt: now(), receiptJws: match[2] };
    });
    candidates.set(record.messageId, saved as unknown as AgentMailboxRecord);
  }
  return { outbound: [...candidates.values()].map(receiptView), inboundCount, persisted: true };
}

export function agentMailboxSummary(outbound: AgentMailboxRecord[], inboundCount: number) {
  const byState: Record<string, number> = {};
  const verified = outbound.map(receiptView);
  for (const r of verified) byState[r.state] = (byState[r.state] ?? 0) + 1;
  return {
    outbound: { total: outbound.length, byState },
    inbound: { total: inboundCount, verification: 'NOT_ASSERTED' },
    receiptVerification: 'AUTHENTICATED_RECEIPT_REQUIRED',
    deadLettered: outbound.filter(r => r.deadLettered).length,
    unacked: verified.filter(r => r.state !== 'ACKED').length,
  };
}
