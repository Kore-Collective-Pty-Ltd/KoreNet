import { createHash } from 'node:crypto';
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
 *   ACKED / RESPONDED — legacy terminal states. They are not trustworthy
 *                without a separately authenticated, durable recipient receipt.
 *                The shared-memory feed is never such a receipt.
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
  opts: Parameters<typeof baseRecord>[0] & { feedHttpStatus?: number | null; state?: AgentMailboxState },
): { record: AgentMailboxObservation | null; duplicate: boolean; persisted: boolean } {
  if (opts.state === 'ACKED' || opts.state === 'RESPONDED') {
    throw new Error('Authenticated recipient receipt required for terminal mailbox state');
  }
  if (!store) return { record: null, duplicate: false, persisted: false };
  const partial = baseRecord(opts);
  const messageId = partial.messageId;
  const existing = store.get(messageId) as unknown as AgentMailboxRecord | undefined;
  const timestamp = now();
  if (existing) {
    const updated = store.update(messageId, (current) => {
      const c = current as unknown as AgentMailboxRecord;
      // Terminal states are not regressed by feed replays.
      const state = c.state === 'ACKED' || c.state === 'RESPONDED'
        ? c.state
        : opts.state ?? (opts.feedHttpStatus != null && opts.feedHttpStatus >= 200 && opts.feedHttpStatus < 300 ? 'DELIVERED' : 'FAILED');
      return {
        ...c,
        attempts: (c.attempts ?? 0) + (opts.feedHttpStatus != null ? 1 : 0),
        feedHttpStatus: opts.feedHttpStatus ?? c.feedHttpStatus ?? null,
        state,
        deadLettered: state === 'FAILED' && ((c.attempts ?? 0) + 1) >= MAX_ATTEMPTS,
        updatedAt: timestamp,
      } as Record<string, unknown>;
    }) as unknown as AgentMailboxRecord;
    return { record: observeMailboxRecord(updated), duplicate: true, persisted: true };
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

/**
 * Compatibility read for historical feed callers. A shared-memory envelope
 * can assert any sender, recipient, correlation and even its own verification.
 * Never persist or acknowledge such input. The authenticated receipt producer
 * and transactional reconciliation must be wired separately before enabling
 * terminal state transitions. Do not retry or rewrite historical dispatches.
 */
export function reconcileAgentMailbox(
  store: NodeDeskCrossingStore | undefined,
  _feedMessages: unknown[],
): { outbound: AgentMailboxObservation[]; inboundCount: number; persisted: boolean;
     receiptVerification: 'AUTHENTICATED_RECEIPT_REQUIRED' } {
  const receiptVerification = 'AUTHENTICATED_RECEIPT_REQUIRED' as const;
  if (!store) return { outbound: [], inboundCount: 0, persisted: false, receiptVerification };
  const outbound = (store.values() as unknown as AgentMailboxRecord[])
    .filter(record => record.direction === 'outbound').map(observeMailboxRecord);
  return { outbound, inboundCount: 0, persisted: true, receiptVerification };
}

export function agentMailboxSummary(outbound: AgentMailboxObservation[], inboundCount: number) {
  const byState: Record<string, number> = {};
  for (const r of outbound) {
    const state = r.state === 'ACKED' || r.state === 'RESPONDED' ? 'UNVERIFIED_TERMINAL' : r.state;
    byState[state] = (byState[state] ?? 0) + 1;
  }
  return {
    outbound: { total: outbound.length, byState },
    inbound: { total: inboundCount, verification: 'NOT_ASSERTED' },
    receiptVerification: 'AUTHENTICATED_RECEIPT_REQUIRED',
    deadLettered: outbound.filter(r => r.deadLettered).length,
    unacked: outbound.length, // no authenticated receipt source is wired here
  };
}
