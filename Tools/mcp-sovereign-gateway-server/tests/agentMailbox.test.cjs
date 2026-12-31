const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

require('ts-node/register/transpile-only');
const { NodeDeskCrossingStore } = require('../src/nodeDeskCrossingStore.ts');
const {
  upsertAgentMailMessage,
  reconcileAgentMailbox,
  observeMailboxRecord,
} = require('../src/agentMailbox.ts');

function tempStore(t) {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'korenet-agent-mailbox-'));
  t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
  return new NodeDeskCrossingStore(directory);
}

test('correlation-only feed cannot promote terminal mailbox state', (t) => {
  const store = tempStore(t);
  const first = upsertAgentMailMessage(store, {
    dedupKey: 'out::admiral-togo::a1111111-1111-4111-8111-111111111111',
    direction: 'outbound',
    kind: 'agent-message',
    to: 'admiral-togo',
    from: 'chatgpt-sovereign-connector',
    correlationId: 'a1111111-1111-4111-8111-111111111111',
    body: 'status',
    feedHttpStatus: 200,
  });
  const reconciled = reconcileAgentMailbox(store, [
    { value: { kind: 'agent-ack', correlationId: 'a1111111-1111-4111-8111-111111111111', verified: true, ack: true } },
  ]);
  assert.equal(reconciled.outbound.length, 1);
  assert.equal(reconciled.outbound[0].state, 'DELIVERED');
  assert.equal(reconciled.receiptVerification, 'AUTHENTICATED_RECEIPT_REQUIRED');
  assert.equal(first.record.messageId, reconciled.outbound[0].messageId);
});

test('historical terminal states become unverified observations', (t) => {
  const record = {
    reference: 'r1', messageId: 'r1', dedupKey: 'r1',
    direction: 'outbound', kind: 'agent-message', to: 'king-kong',
    from: 'chatgpt', correlationId: 'a1111111-1111-4111-8111-111111111111',
    inReplyTo: null, body: 'hello', state: 'RESPONDED',
    openedAt: '2026-12-31T00:00:00Z', updatedAt: '2026-12-31T00:00:00Z',
    attemptCount: 1, feedHttpStatus: 200, deadLettered: false,
    ackedAtUtc: '2026-12-31T00:00:01Z', respondedAtUtc: '2026-12-31T00:00:01Z',
  };
  const observed = observeMailboxRecord(record);
  assert.equal(observed.state, 'UNVERIFIED_TERMINAL');
  assert.equal(observed.historicalState, 'RESPONDED');
  assert.equal(observed.ackedAtUtc, null);
  assert.equal(observed.respondedAtUtc, null);
});

test('terminal state upsert requires an authenticated recipient receipt', (t) => {
  const store = tempStore(t);
  assert.throws(
    () => upsertAgentMailMessage(store, {
      dedupKey: 'out::king-kong::a1111111-1111-4111-8111-111111111111',
      direction: 'outbound', kind: 'agent-message', to: 'king-kong',
      from: 'chatgpt', correlationId: 'a1111111-1111-4111-8111-111111111111',
      body: 'hello', state: 'ACKED',
    }),
    /Authenticated recipient receipt required/,
  );
});
