import { createHash } from 'node:crypto';
import { NodeDeskCrossingStore } from './nodeDeskCrossingStore.js';

export type AgentMailboxState =
  | 'CREATED'
  | 'QUEUED'
  | 'DISPATCHED'
  | 'DELIVERY_UNVERIFIED'
  | 'RECIPIENT_COMMITTED'
  | 'ACK_VERIFIED'
  | 'EXECUTION_STARTED'
  | 'EXECUTION_VERIFIED'
  | 'RESPONSE_RECEIVED'
  | 'RESPONSE_VERIFIED'
  | 'COMPLETED'
  | 'FAILED'
  | 'DEAD_LETTERED'
  | 'EVIDENCE_QUARANTINED'
  | 'DELIVERED'
  | 'ACKED'
  | 'RESPONDED';

export interface AgentMailboxRecord {
  reference: string;
  messageId: string;
  dedupKey: string;
  direction: 'outbound' | 'inbound';
  kind: string;
  to: string;
  from: string;
  correlationId: string;
  inReplyTo: string | null;
  body: string;
  state: AgentMailboxState;
  openedAt: string;
  updatedAt: string;
  attemptCount: number;
  feedHttpStatus: number | null;
  deadLettered: boolean;
  ackedAtUtc: string | null;
  respondedAtUtc: string | null;
}

export type AgentMailboxObservation = Omit<AgentMailboxRecord, 'state'> & {
  state: AgentMailboxState | 'UNVERIFIED_TERMINAL';
  historicalState?: 'ACKED' | 'RESPONDED';
};

function now(): string {
  return new Date().toISOString();
}

function slug(value: string): string {
  return value.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'unknown';
}

export function agentMailboxMessageId(dedupKey: string, body: string): string {
  return createHash('sha256').update(`${dedupKey}\n${body}`).digest('hex');
}

export function observeMailboxRecord(record: AgentMailboxRecord): AgentMailboxObservation {
  if (record.state === 'ACKED' || record.state === 'RESPONDED') {
    return {
      ...record,
      state: 'UNVERIFIED_TERMINAL',
      historicalState: record.state,
      ackedAtUtc: null,
      respondedAtUtc: null,
    };
  }
  return { ...record };
}

export function upsertAgentMailMessage(
  store: NodeDeskCrossingStore | undefined,
  opts: {
    dedupKey: string;
    direction: 'outbound' | 'inbound';
    kind: string;
    to: string;
    from: string;
    correlationId: string;
    inReplyTo?: string | null;
    body: string;
    feedHttpStatus?: number | null;
    state?: AgentMailboxState;
  },
): { record: AgentMailboxObservation | null; duplicate: boolean; persisted: boolean } {
  if (opts.state === 'ACKED' || opts.state === 'RESPONDED') {
    throw new Error('Authenticated recipient receipt required for terminal mailbox state');
  }
  if (!store) return { record: null, duplicate: false, persisted: false };

  const messageId = agentMailboxMessageId(opts.dedupKey, opts.body);
  const existing = store.get(messageId);
  if (existing) {
    const record = existing as unknown as AgentMailboxRecord;
    const updated = store.update(messageId, (current) => ({
      ...current,
      updatedAt: now(),
      attemptCount: record.attemptCount + (opts.feedHttpStatus != null ? 1 : 0),
      feedHttpStatus: opts.feedHttpStatus ?? record.feedHttpStatus,
      state: opts.state ?? record.state,
    })) as unknown as AgentMailboxRecord;
    return { record: observeMailboxRecord(updated), duplicate: true, persisted: true };
  }

  const timestamp = now();
  const delivered = opts.feedHttpStatus != null && opts.feedHttpStatus >= 200 && opts.feedHttpStatus < 300;
  const record: AgentMailboxRecord = {
    reference: messageId,
    messageId,
    dedupKey: opts.dedupKey,
    direction: opts.direction,
    kind: opts.kind,
    to: opts.to,
    from: opts.from,
    correlationId: opts.correlationId,
    inReplyTo: opts.inReplyTo ?? null,
    body: opts.body,
    state: opts.state ?? (delivered ? 'DELIVERED' : 'FAILED'),
    openedAt: timestamp,
    updatedAt: timestamp,
    attemptCount: opts.feedHttpStatus == null ? 0 : 1,
    feedHttpStatus: opts.feedHttpStatus ?? null,
    deadLettered: opts.feedHttpStatus != null && !delivered,
    ackedAtUtc: null,
    respondedAtUtc: null,
  };
  store.create(messageId, record as unknown as Record<string, unknown>);
  return { record: observeMailboxRecord(record), duplicate: false, persisted: true };
}

export function reconcileAgentMailbox(
  store: NodeDeskCrossingStore | undefined,
  _feedMessages: unknown[],
): {
  outbound: AgentMailboxObservation[];
  inboundCount: number;
  persisted: boolean;
  receiptVerification: 'AUTHENTICATED_RECEIPT_REQUIRED';
} {
  if (!store) {
    return { outbound: [], inboundCount: 0, persisted: false, receiptVerification: 'AUTHENTICATED_RECEIPT_REQUIRED' };
  }
  const outbound = (store.values() as unknown as AgentMailboxRecord[])
    .filter((record) => record.direction === 'outbound')
    .map(observeMailboxRecord);
  return {
    outbound,
    inboundCount: 0,
    persisted: true,
    receiptVerification: 'AUTHENTICATED_RECEIPT_REQUIRED',
  };
}

export function agentMailboxSummary(outbound: AgentMailboxObservation[], inboundCount: number) {
  const byState: Record<string, number> = {};
  for (const record of outbound) {
    byState[record.state] = (byState[record.state] ?? 0) + 1;
  }
  return {
    outbound: { total: outbound.length, byState },
    inbound: { total: inboundCount, verification: 'NOT_ASSERTED' },
    receiptVerification: 'AUTHENTICATED_RECEIPT_REQUIRED',
    deadLettered: outbound.filter((record) => record.deadLettered).length,
    unacked: outbound.length,
  };
}
