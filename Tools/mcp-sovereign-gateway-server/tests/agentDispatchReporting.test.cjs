const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { randomUUID } = require('node:crypto');
const ts = require('typescript');
const vm = require('node:vm');
const { NodeDeskCrossingStore } = require('../dist/nodeDeskCrossingStore.js');
const { agentMailboxMessageId, upsertAgentMailMessage } = require('../dist/agentMailbox.js');

const source = fs.readFileSync(path.join(__dirname, '../src/index.ts'), 'utf8');
const ast = ts.createSourceFile('index.ts', source, ts.ScriptTarget.Latest, true);
const fn = ast.statements.find(n => ts.isFunctionDeclaration(n) && n.name?.text === 'agentsAsk');
assert.ok(fn);
const js = ts.transpileModule(fn.getText(ast), { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText;

function fixture(t, mail, plan, failDeliveryPersistence = false) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'dispatch-report-test-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const mailboxDir = path.join(root, 'mailbox');
  const intentDir = path.join(root, 'intent');
  fs.mkdirSync(mailboxDir);
  fs.mkdirSync(intentDir);
  const agentMailboxStore = new NodeDeskCrossingStore(mailboxDir);
  const agentDispatchIntentStore = new NodeDeskCrossingStore(intentDir);
  if (failDeliveryPersistence) agentMailboxStore.update = () => { throw Error('fixture storage failure'); };
  const correlationId = randomUUID();
  const calls = { mail: 0, plan: 0 };
  const ctx = {
    GATE_AGENT_DISPATCH: 'confirm:', confirmationDigest: () => 'digest',
    gateRequired: () => ({ gated: true }),
    toolResult: (...args) => ({ decision: args[4], result: args[6] }),
    agentMailKey: (agent, corr) => agent + '/' + corr,
    buildAgentMailValue: () => ({}), agentMailboxMessageId, agentMailSlug: x => x,
    agentMailboxPersisted: fn => {
      try { return { persisted: true, value: fn() }; }
      catch { return { persisted: false, value: null }; }
    },
    agentMailboxStore, agentDispatchIntentStore, upsertAgentMailMessage,
    CHATGPT_KOREID: 'connector', questConfigured: () => true,
    agentMailPost: async () => {
      calls.mail++;
      if (mail instanceof Error) throw mail;
      return { httpStatus: mail, payload: {} };
    },
    benjiiDelegateSignedRequest: async () => {
      calls.plan++;
      if (plan instanceof Error) throw plan;
      return { httpStatus: plan, payload: { status: 'RESPONDED', dispatchedTo: 'spoof',
        recipientAcknowledged: true, workerAccepted: true, executionVerified: true,
        autoExecutable: true, planId: 'p' } };
    },
    benjiiDelegateRequest: async () => { throw Error('unexpected fallback'); },
  };
  const ask = vm.runInNewContext(js + '\n agentsAsk', ctx);
  return { calls, correlationId, agentMailboxStore, agentDispatchIntentStore,
    invoke: (agent = 'benjii-prime', body = 'hello') => ask(correlationId, agent, body, 'confirm:' + agent + ':digest') };
}

for (const [mail, plan, accepted, decision] of [
  [200, 200, true, 'DELEGATED_DISPATCH'],
  [200, 503, false, 'MAILBOX_ACCEPTED_ORCHESTRATION_UNVERIFIED'],
  [200, Error('timeout'), false, 'MAILBOX_ACCEPTED_ORCHESTRATION_UNVERIFIED'],
  [200, Object.assign(Error('forbidden'), { httpStatus: 403 }), false, 'GATED_QUEST_REJECTED'],
]) {
  test('successful durable mailbox and independent plan outcome ' + String(plan), async t => {
    const f = fixture(t, mail, plan);
    const r = await f.invoke();
    assert.equal(r.decision, decision);
    assert.equal(r.result.dispatchedTo, 'benjii-prime');
    assert.equal(r.result.targetAgent, 'benjii-prime');
    assert.equal(r.result.orchestrationAccepted, accepted);
    assert.equal(r.result.recipientAcknowledged, false);
    assert.equal(r.result.workerAccepted, false);
    assert.equal(r.result.executionVerified, false);
    assert.equal(r.result.autoExecutable, false);
    assert.equal(r.result.dispatchStatus, 'MAILBOX_ACCEPTED');
    assert.equal(r.result.delivery.agentMail.mailboxPersisted, true);
    assert.equal(f.agentMailboxStore.values()[0].state, 'DELIVERED');
    assert.equal(f.agentMailboxStore.values()[0].feedHttpStatus, 200);
    assert.equal(f.agentDispatchIntentStore.get(f.correlationId).recipient, 'benjii-prime');
    assert.deepEqual(f.calls, { mail: 1, plan: 1 });
    if (accepted) {
      assert.equal(r.result.planId, 'p');
      assert.equal(r.result.orchestrationReport.executionVerified, true);
      assert.equal(r.result.executionVerified, false);
    }
    assert.equal((await f.invoke()).decision, 'DISPATCH_RECONCILIATION_REQUIRED');
    assert.equal((await f.invoke('benjii-prime', 'different')).decision, 'DISPATCH_RECONCILIATION_REQUIRED');
    assert.equal((await f.invoke('another-agent')).decision, 'DISPATCH_RECONCILIATION_REQUIRED');
    assert.deepEqual(f.calls, { mail: 1, plan: 1 });
  });
}
for (const mail of [502, Error('timeout')]) {
  test('uncertain mailbox transport stops before orchestration ' + String(mail), async t => {
    const f = fixture(t, mail, 200);
    const r = await f.invoke();
    assert.equal(r.decision, 'DISPATCH_RECONCILIATION_REQUIRED');
    assert.equal(r.result.dispatchState, 'OUTCOME_UNKNOWN');
    assert.equal(r.result.delivery.agentMail.written, false);
    assert.equal(r.result.delivery.agentMail.httpStatus, typeof mail === 'number' ? mail : null);
    assert.equal(r.result.executionVerified, false);
    assert.equal(f.agentMailboxStore.values()[0].state, 'FAILED');
    assert.equal((await f.invoke()).decision, 'DISPATCH_RECONCILIATION_REQUIRED');
    assert.deepEqual(f.calls, { mail: 1, plan: 0 });
  });
}
test('accepted transport but durable update failed: reconcile; do not plan or retry', async t => {
  const f = fixture(t, 200, 200, true);
  const r = await f.invoke();
  assert.equal(r.decision, 'DISPATCH_RECONCILIATION_REQUIRED');
  assert.equal(r.result.delivery.agentMail.written, true);
  assert.equal(r.result.delivery.agentMail.mailboxPersisted, false);
  assert.equal(r.result.executionVerified, false);
  assert.equal(f.agentMailboxStore.values()[0].state, 'QUEUED');
  assert.equal((await f.invoke()).decision, 'DISPATCH_RECONCILIATION_REQUIRED');
  assert.deepEqual(f.calls, { mail: 1, plan: 0 });
});
