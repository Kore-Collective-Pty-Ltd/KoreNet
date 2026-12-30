const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const { NodeDeskCrossingStore } = require('../dist/nodeDeskCrossingStore.js');
const {
  agentMailboxMessageId,
  upsertAgentMailMessage,
  reconcileAgentMailbox,
  agentMailboxSummary,
} = require('../dist/agentMailbox.js');

const CORR = '123e4567-e89b-42d3-a456-426614174000';

function tempStore(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'agent-mailbox-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  return new NodeDeskCrossingStore(dir);
}

function outboundOpts(overrides = {}) {
  return {
    dedupKey: `out::admiral-togo::${CORR}`,
    direction: 'outbound',
    kind: 'agent-message',
    to: 'admiral-togo',
    from: 'chatgpt-sovereign-connector',
    correlationId: CORR,
    body: 'status?',
    feedKey: `to::admiral-togo::${CORR}`,
    feedHttpStatus: 200,
    ...overrides,
  };
}

test('messageId is deterministic for identical dispatches', () => {
  assert.equal(agentMailboxMessageId('k', 'b'), agentMailboxMessageId('k', 'b'));
  assert.notEqual(agentMailboxMessageId('k', 'b'), agentMailboxMessageId('k', 'c'));
});

test('outbound record persists DELIVERED on feed 2xx and dedups replays', (t) => {
  const store = tempStore(t);
  const first = upsertAgentMailMessage(store, outboundOpts());
  assert.equal(first.persisted, true);
  assert.equal(first.duplicate, false);
  assert.equal(first.record.state, 'DELIVERED');
  assert.equal(first.record.attempts, 1);

  const replay = upsertAgentMailMessage(store, outboundOpts());
  assert.equal(replay.duplicate, true);
  assert.equal(replay.record.messageId, first.record.messageId);
});

test('feed failure records FAILED and dead-letters at three attempts', (t) => {
  const store = tempStore(t);
  const fail = () => upsertAgentMailMessage(store, outboundOpts({ feedHttpStatus: 502 }));
  assert.equal(fail().record.state, 'FAILED');
  assert.equal(fail().record.deadLettered, false);
  const third = fail();
  assert.equal(third.record.attempts, 3);
  assert.equal(third.record.deadLettered, true);
});

test('correlation-matched historical feed cannot ACK or respond, even with asserted verification', (t) => {
  const store = tempStore(t);
  const first = upsertAgentMailMessage(store, outboundOpts());
  const before = store.get(first.record.messageId);
  const feed = [
    { value: { kind: 'agent-ack', to: 'chatgpt-sovereign-connector', from: { agent: 'admiral-togo' }, inReplyTo: CORR, correlationId: CORR, verified: true, ack: true } },
    { value: { kind: 'agent-message', to: 'chatgpt-sovereign-connector', from: { agent: 'admiral-togo' }, inReplyTo: CORR, correlationId: CORR, verified: true, message: 'reply' } },
    { value: { kind: 'agent-ack', to: 'other', from: { agent: 'spoofed' }, inReplyTo: CORR, correlationId: CORR, verified: true } },
  ];
  for (let attempt = 0; attempt < 2; attempt++) {
    const result = reconcileAgentMailbox(store, feed);
    assert.equal(result.persisted, true);
    assert.equal(result.receiptVerification, 'AUTHENTICATED_RECEIPT_REQUIRED');
    assert.equal(result.inboundCount, 0);
    assert.equal(result.outbound[0].state, 'DELIVERED');
    assert.equal(result.outbound[0].ackedAtUtc, null);
    assert.equal(result.outbound[0].respondedAtUtc, null);
    assert.deepEqual(store.get(first.record.messageId), before);
    assert.equal(store.values().length, 1);
  }
});

test('historical terminal status is projected as unverified without rewriting an existing record', (t) => {
  const store = tempStore(t);
  const first = upsertAgentMailMessage(store, outboundOpts());
  store.update(first.record.messageId, r => ({ ...r, state: 'RESPONDED', respondedAtUtc: '2026-12-30T21:32:56Z' }));
  const before = store.get(first.record.messageId);
  const result = reconcileAgentMailbox(store, []);
  assert.equal(result.outbound[0].state, 'UNVERIFIED_TERMINAL');
  assert.equal(result.outbound[0].historicalState, 'RESPONDED');
  assert.equal(result.outbound[0].respondedAtUtc, null);
  assert.deepEqual(store.get(first.record.messageId), before);
  const summary = agentMailboxSummary(result.outbound, result.inboundCount);
  assert.deepEqual(summary.outbound.byState, { UNVERIFIED_TERMINAL: 1 });
  assert.equal(summary.unacked, 1);
  assert.deepEqual(agentMailboxSummary([before], 0).outbound.byState, { UNVERIFIED_TERMINAL: 1 });
  const replay = upsertAgentMailMessage(store, outboundOpts());
  assert.equal(replay.record.state, 'UNVERIFIED_TERMINAL');
  assert.equal(store.get(first.record.messageId).state, 'RESPONDED');
});

test('generic upsert cannot manufacture terminal state', (t) => {
  const store = tempStore(t);
  for (const state of ['ACKED', 'RESPONDED']) {
    assert.throws(() => upsertAgentMailMessage(store, outboundOpts({ state })), /Authenticated recipient receipt required/);
  }
  assert.equal(store.values().length, 0);
});

test('unavailable store reports persisted:false instead of claiming state', () => {
  const result = upsertAgentMailMessage(undefined, outboundOpts());
  assert.equal(result.persisted, false);
  assert.equal(result.record, null);
  const rec = reconcileAgentMailbox(undefined, []);
  assert.equal(rec.persisted, false);
  const summary = agentMailboxSummary([], 0);
  assert.equal(summary.outbound.total, 0);
});
