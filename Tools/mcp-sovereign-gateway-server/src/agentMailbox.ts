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
 *   ACKED      — a recipient agent-ack or reply referencing the correlationId
 *                was observed on the feed
 *   RESPONDED  — a recipient reply (non-ack) referencing the correlationId was
 *                observed on the feed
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
): { record: AgentMailboxRecord | null; duplicate: boolean; persisted: boolean } {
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
    return { record: updated, duplicate: true, persisted: true };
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
 * Scan persisted outbound records and apply observed recipient traffic.
 * `feedMessages` are raw agent-mail change entries ({ value: {...} }).
 * A feed entry is an acknowledgement when kind==='agent-ack' or value.ack===true;
 * any other agent-message referencing the correlationId counts as a response.
 */
export function reconcileAgentMailbox(
  store: NodeDeskCrossingStore | undefined,
  feedMessages: unknown[],
): { outbound: AgentMailboxRecord[]; inboundCount: number; persisted: boolean } {
  if (!store) return { outbound: [], inboundCount: 0, persisted: false };
  const timestamp = now();
  let inboundCount = 0;
  const acks = new Map<string, string>(); // correlationId -> observedAt
  const responses = new Map<string, string>();

  for (const change of feedMessages) {
    const changeRec = change as Record<string, unknown> | null;
    const v = (changeRec?.['value'] ?? null) as Record<string, unknown> | null;
    if (!v || typeof v !== 'object' || Array.isArray(v)) continue;
    if (v['kind'] !== 'agent-message' && v['kind'] !== 'agent-ack') continue;
    const correlationId = typeof v['correlationId'] === 'string' ? v['correlationId'] : null;
    const inReplyTo = typeof v['inReplyTo'] === 'string' ? v['inReplyTo'] : null;
    const isAck = v['kind'] === 'agent-ack' || v['ack'] === true;
    const refCorr = inReplyTo ?? correlationId;
    if (refCorr) {
      if (isAck) acks.set(refCorr, timestamp); else responses.set(refCorr, timestamp);
    }
  }

  const all = store.values() as unknown as AgentMailboxRecord[];
  const outbound = all.filter(r => r.direction === 'outbound');
  for (const record of outbound) {
    const ackAt = acks.get(record.correlationId);
    const respAt = responses.get(record.correlationId);
    if (!ackAt && !respAt) continue;
    const nextState: AgentMailboxState = ackAt ? 'ACKED' : record.state === 'ACKED' ? 'ACKED' : 'RESPONDED';
    store.update(record.messageId, (current) => {
      const c = current as unknown as AgentMailboxRecord;
      return {
        ...c,
        state: nextState,
        ackedAtUtc: ackAt ?? c.ackedAtUtc ?? null,
        respondedAtUtc: respAt ?? c.respondedAtUtc ?? null,
        updatedAt: timestamp,
      } as Record<string, unknown>;
    });
  }

  // Persist inbound copies of connector-addressed feed traffic for a durable
  // inbox record (dedup by messageId derived from the feed entry).
  for (const change of feedMessages) {
    const changeRec = change as Record<string, unknown> | null;
    const v = (changeRec?.['value'] ?? null) as Record<string, unknown> | null;
    if (!v || typeof v !== 'object' || Array.isArray(v)) continue;
    if (v['kind'] !== 'agent-message' && v['kind'] !== 'agent-ack') continue;
    const correlationId = typeof v['correlationId'] === 'string' ? v['correlationId'] : null;
    if (!correlationId) continue;
    const body = typeof v['message'] === 'string' ? v['message'] : '';
    const dedupKey = `in::${agentMailSlugSafe(String(v['to'] ?? ''))}::${correlationId}`;
    try {
      const result = upsertAgentMailMessage(store, {
        dedupKey,
        direction: 'inbound',
        kind: v['kind'] === 'agent-ack' ? 'agent-ack' : 'agent-message',
        to: String(v['to'] ?? ''),
        from: String((v['from'] as Record<string, unknown> | undefined)?.['agent'] ?? 'unknown'),
        correlationId,
        inReplyTo: typeof v['inReplyTo'] === 'string' ? v['inReplyTo'] : null,
        body,
        state: 'DELIVERED',
      });
      if (result.persisted && !result.duplicate) inboundCount += 1;
    } catch { /* dedup collision on partial key — skip */ }
  }

  const refreshed = store.values() as unknown as AgentMailboxRecord[];
  return {
    outbound: refreshed.filter(r => r.direction === 'outbound'),
    inboundCount,
    persisted: true,
  };
}

function agentMailSlugSafe(value: string): string {
  return value.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'unknown';
}

export function agentMailboxSummary(outbound: AgentMailboxRecord[], inboundCount: number) {
  const byState: Record<string, number> = {};
  for (const r of outbound) byState[r.state] = (byState[r.state] ?? 0) + 1;
  return {
    outbound: { total: outbound.length, byState },
    inbound: { total: inboundCount },
    deadLettered: outbound.filter(r => r.deadLettered).length,
    unacked: outbound.filter(r => r.state === 'DELIVERED' || r.state === 'QUEUED' || r.state === 'FAILED').length,
  };
}
