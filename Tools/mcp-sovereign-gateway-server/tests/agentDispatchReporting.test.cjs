const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../src/index.ts'), 'utf8');
const ast = ts.createSourceFile('index.ts', source, ts.ScriptTarget.Latest, true);
const fn = ast.statements.find(n => ts.isFunctionDeclaration(n) && n.name?.text === 'agentsAsk');
assert.ok(fn);
const js = ts.transpileModule(fn.getText(ast), { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText;
const corr = 'e55d90a3-0571-4ac9-915f-fef7b2a25f39';
async function invoke(mail, plan, options = {}) {
  const calls = { mail: 0, plan: 0, writes: [], reservations: 0 };
  let saved = options.existing ? { messageId: 'id', state: 'QUEUED' } : undefined;
  const ctx = {
    GATE_AGENT_DISPATCH: 'confirm:', confirmationDigest: () => 'digest',
    gateRequired: () => ({ gated: true }),
    toolResult: (...args) => ({ decision: args[4], result: args[6] }),
    agentMailKey: () => 'key', buildAgentMailValue: () => ({}),
    agentMailboxMessageId: () => 'id',
    agentMailboxPersisted: fn => { try { return { persisted: true, value: fn() }; } catch { return { persisted: false, value: null }; } },
    agentMailboxStore: { get: () => saved },
    agentDispatchIntentStore: { create: () => { calls.reservations++; if (options.reservationConflict) throw Error('duplicate correlation'); } },
    upsertAgentMailMessage: (_store, record) => {
      calls.writes.push(record.state);
      if (record.state === 'DELIVERED' && options.persistFailure) throw Error('storage unavailable');
      const duplicate = Boolean(saved);
      saved = { ...record, messageId: 'id' };
      return { persisted: true, record: saved, duplicate };
    },
    CHATGPT_KOREID: 'connector', questConfigured: () => true,
    agentMailPost: async () => { calls.mail++; if (mail instanceof Error) throw mail; return { httpStatus: mail, payload: {} }; },
    benjiiDelegateSignedRequest: async () => { calls.plan++; if (plan instanceof Error) throw plan;
      return { httpStatus: plan, payload: { status: 'RESPONDED', dispatchedTo: 'spoof', recipientAcknowledged: true, executionVerified: true, planId: 'p' } }; },
    benjiiDelegateRequest: async () => { throw Error('unexpected fallback'); },
    corr,
  };
  const reply = await vm.runInNewContext(js + '\n agentsAsk(corr,"benjii-prime","hello","confirm:benjii-prime:digest")', ctx);
  return { reply, calls, saved };
}
for (const [plan, accepted, decision] of [
  [200, true, 'DELEGATED_DISPATCH'],
  [503, false, 'MAILBOX_ACCEPTED_ORCHESTRATION_UNVERIFIED'],
  [Error('timeout'), false, 'MAILBOX_ACCEPTED_ORCHESTRATION_UNVERIFIED'],
  [Object.assign(Error('forbidden'), { httpStatus: 403 }), false, 'GATED_QUEST_REJECTED'],
]) {
  test('durable mailbox acceptance remains separate from plan and reply: ' + decision, async () => {
    const { reply: r, calls, saved } = await invoke(200, plan);
    assert.equal(r.decision, decision);
    assert.equal(r.result.dispatchedTo, 'benjii-prime');
    assert.equal(r.result.orchestrationAccepted, accepted);
    assert.equal(r.result.recipientAcknowledged, false);
    assert.equal(r.result.executionVerified, false);
    assert.equal(r.result.dispatchStatus, 'MAILBOX_ACCEPTED');
    assert.equal(r.result.delivery.agentMail.mailboxPersisted, true);
    assert.equal(saved.state, 'DELIVERED');
    assert.equal(saved.feedHttpStatus, 200);
    assert.deepEqual(calls.writes, ['QUEUED', 'DELIVERED']);
    assert.equal(calls.mail, 1); assert.equal(calls.plan, 1);
  });
}
for (const mail of [502, Error('timeout')]) {
  test('uncertain mailbox outcome fails closed without planning or retry: ' + String(mail), async () => {
    const { reply: r, calls, saved } = await invoke(mail, 200);
    assert.equal(r.decision, 'DISPATCH_RECONCILIATION_REQUIRED');
    assert.equal(r.result.recipientAcknowledged, false);
    assert.equal(r.result.executionVerified, false);
    assert.equal(calls.mail, 1); assert.equal(calls.plan, 0);
    assert.equal(saved.state, 'FAILED');
  });
}
test('accepted transport with failed durable readback does not plan or retry', async () => {
  const { reply: r, calls } = await invoke(200, 200, { persistFailure: true });
  assert.equal(r.decision, 'DISPATCH_RECONCILIATION_REQUIRED');
  assert.equal(r.result.delivery.agentMail.written, true);
  assert.equal(r.result.delivery.agentMail.mailboxPersisted, false);
  assert.equal(calls.mail, 1); assert.equal(calls.plan, 0);
});
for (const options of [{ existing: true }, { reservationConflict: true }]) {
  test('existing or conflicting intent never resubmits', async () => {
    const { reply: r, calls } = await invoke(200, 200, options);
    assert.equal(r.decision, 'DISPATCH_RECONCILIATION_REQUIRED');
    assert.equal(calls.mail, 0); assert.equal(calls.plan, 0);
  });
}
