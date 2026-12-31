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

test('outbound echo, plain replies and self-asserted ACKs cannot advance state', t => {
  const store = tempStore(t);
  const {record} = upsertAgentMailMessage(store, outboundOpts());
  const feed = [
    {value:{kind:'agent-message',to:record.to,correlationId:CORR,message:record.body}},
    {value:{kind:'agent-message',to:record.from,inReplyTo:CORR,message:'OK',verified:true}},
    {value:{kind:'agent-ack',to:record.from,inReplyTo:CORR,verified:true,ack:true}},
  ];
  const result = reconcileAgentMailbox(store,feed);
  assert.equal(result.inboundCount,0);
  assert.equal(store.values().length,1);
  assert.equal(result.outbound[0].state,'DELIVERED');
  assert.equal(result.outbound[0].respondedAtUtc,null);
  assert.equal(result.outbound[0].ackedAtUtc,null);
});

test('unbacked terminal states from earlier versions remain pending without rewriting history', t => {
  const store = tempStore(t);
  const {record} = upsertAgentMailMessage(store,outboundOpts());
  for (const state of ['RESPONDED','ACKED']) {
    store.update(record.messageId, r=>({...r,state,ackedAtUtc:r.openedAt,respondedAtUtc:r.openedAt}));
    const view = reconcileAgentMailbox(store,[]).outbound;
    assert.equal(view[0].state,'DELIVERED');
    assert.equal(agentMailboxSummary(view,0).unacked,1);
    assert.equal(store.get(record.messageId).state,state);
  }
});

test('commit must bind the pinned recipient, message, audience, correlation and time', t => {
  const { generateKeyPairSync, sign, randomUUID } = require('node:crypto');
  const store = tempStore(t);
  const {record} = upsertAgentMailMessage(store,outboundOpts());
  const pair = generateKeyPairSync('ed25519');
  const previous = process.env.AGENT_MAIL_RECEIPT_KEYS;
  t.after(()=>{if(previous===undefined) delete process.env.AGENT_MAIL_RECEIPT_KEYS;
    else process.env.AGENT_MAIL_RECEIPT_KEYS=previous;});
  const keys = JSON.stringify([{agent:record.to,kid:'test',publicKey:pair.publicKey.export({type:'spki',format:'pem'})}]);
  const encode = x => Buffer.from(JSON.stringify(x)).toString('base64url');
  function envelope(override={}, key=pair.privateKey){
    const header=encode({alg:'EdDSA',typ:'agent-ack+jwt',kid:'test'});
    const claims=encode({iss:record.to,aud:record.from,sub:record.messageId,correlationId:CORR,
      event:'agent-mail.committed',jti:randomUUID(),iat:Math.floor(Date.now()/1000),...override});
    const data=header+'.'+claims;
    const jws=data+'.'+sign(null,Buffer.from(data),key).toString('base64url');
    return {value:{kind:'agent-message',to:record.from,inReplyTo:CORR,message:'agent-ack:'+record.messageId+':'+jws}};
  }
  const valid=envelope();
  delete process.env.AGENT_MAIL_RECEIPT_KEYS;
  assert.equal(reconcileAgentMailbox(store,[valid]).inboundCount,0);
  process.env.AGENT_MAIL_RECEIPT_KEYS=keys;
  const invalid = [envelope({iss:'other'}),envelope({sub:'0'.repeat(32)}),envelope({correlationId:randomUUID()}),
    envelope({aud:'fleet'}),envelope({iat:1}),envelope({iat:Math.floor(Date.now()/1000)+120}),
    envelope({},generateKeyPairSync('ed25519').privateKey),{value:{...valid.value,to:'*'}},
    {value:{...valid.value,inReplyTo:randomUUID()}},envelope({event:'agent-mail.sent'})];
  assert.equal(reconcileAgentMailbox(store,invalid).outbound[0].state,'DELIVERED');
  assert.equal(reconcileAgentMailbox(store,[valid],randomUUID()).outbound.length,0);
  const result = reconcileAgentMailbox(store,[valid,valid],CORR);
  assert.equal(result.inboundCount,1);
  assert.equal(result.outbound[0].state,'ACKED');
  assert.ok(result.outbound[0].ackedAtUtc);
  assert.equal(result.outbound[0].respondedAtUtc,null);
  const before=store.get(record.messageId);
  assert.equal(reconcileAgentMailbox(store,[valid]).inboundCount,0);
  assert.deepEqual(store.get(record.messageId),before);
  assert.equal(reconcileAgentMailbox(store,[]).outbound[0].state,'ACKED');
  delete process.env.AGENT_MAIL_RECEIPT_KEYS;
  assert.equal(reconcileAgentMailbox(store,[]).outbound[0].state,'DELIVERED');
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
