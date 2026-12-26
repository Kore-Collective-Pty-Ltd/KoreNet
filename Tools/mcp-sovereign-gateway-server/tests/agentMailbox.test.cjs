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

test('reconcile marks outbound ACKED on agent-ack and RESPONDED on reply', (t) => {
  const store = tempStore(t);
  upsertAgentMailMessage(store, outboundOpts());
  const feed = [
    { value: { kind: 'agent-message', to: 'chatgpt-sovereign-connector', from: { agent: 'admiral-togo' }, correlationId: CORR, message: 'ack', ack: true } },
  ];
  const result = reconcileAgentMailbox(store, feed);
  assert.equal(result.persisted, true);
  const record = result.outbound.find(r => r.correlationId === CORR);
  assert.equal(record.state, 'ACKED');
  assert.ok(record.ackedAtUtc);
});

test('reconcile prefers ACKED over RESPONDED and persists inbound copies', (t) => {
  const store = tempStore(t);
  upsertAgentMailMessage(store, outboundOpts());
  const feed = [
    { value: { kind: 'agent-message', to: 'chatgpt-sovereign-connector', from: { agent: 'admiral-togo' }, correlationId: CORR, inReplyTo: CORR, message: 'reply body' } },
    { value: { kind: 'agent-ack', to: 'chatgpt-sovereign-connector', from: { agent: 'admiral-togo' }, correlationId: CORR, inReplyTo: CORR, message: 'ack' } },
  ];
  const result = reconcileAgentMailbox(store, feed);
  const record = result.outbound.find(r => r.correlationId === CORR);
  assert.equal(record.state, 'ACKED');
  assert.ok(record.respondedAtUtc);
  assert.ok(result.inboundCount >= 1);

  // Second reconcile of the same feed must not double-count inbound records.
  const again = reconcileAgentMailbox(store, feed);
  assert.equal(again.inboundCount, 0);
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
