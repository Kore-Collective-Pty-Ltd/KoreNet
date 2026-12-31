const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../src/index.ts'), 'utf8');
const ast = ts.createSourceFile('index.ts', source, ts.ScriptTarget.Latest, true);
const fn = ast.statements.find(n => ts.isFunctionDeclaration(n) && n.name?.text === 'agentsInbox');
assert.ok(fn);
const routing = ast.statements.filter(n => ts.isFunctionDeclaration(n) && ['connectorAddrs','agentMailRecipient'].includes(n.name?.text));
assert.equal(routing.length, 2);
const js = ts.transpileModule([...routing,fn].map(n=>n.getText(ast)).join('\n'), {compilerOptions:{target:ts.ScriptTarget.ES2022}}).outputText;
function invoke(payload, filter, failure, verifiedOnly=false, overrides={}) {
  const context = {AGENT_MAIL_NAMESPACE:'agent-mail', questConfigured:()=>true, benjiiDelegateGet:async()=>{ if (failure) throw failure; return {payload}; },
    toolResult:(...args)=>({decision:args[4],...args[6]}),
    CHATGPT_KOREID:'connector',
    agentMailboxPersisted:()=>{throw new Error('historical feed must not reconcile durable mailbox');},
    agentMailboxStore:undefined,
    reconcileAgentMailbox:()=>null,
    agentMailboxSummary:()=>({persisted:false}),
    z:require('zod').z,...overrides};
  return vm.runInNewContext(js+'\n agentsInbox("request", filter, 20, verifiedOnly)', {...context,filter,verifiedOnly});
}
for (const payload of [null, {}, {changes:[]}, {recipientBound:true,changes:null}, {recipientBound:true,changes:{}}, {recipientBound:true,changes:'invalid'}]) {
  test('malformed mailbox fails closed: '+JSON.stringify(payload), async()=>{
    const r=await invoke(payload);
    assert.equal(r.status,'INBOX_NOT_VERIFIED');
    assert.equal(r.messages,null);
    assert.equal(r.completeness,'UNKNOWN');
  });
}
test('valid empty mailbox is distinct from malformed response',async()=>{
  const r=await invoke({recipientBound:true,changes:[]});
  assert.equal(r.status,'OK'); assert.equal(r.count,0);
});
test('valid mailbox filters other recipients and unrelated correlations',async()=>{
  const id='af623259-027a-4760-9b26-8e0a03a90811';
  const r=await invoke({recipientBound:true,changes:[{value:{kind:'agent-message',to:'other',inReplyTo:id}},{value:{kind:'agent-message',to:'connector',inReplyTo:'other'}},{value:{kind:'agent-message',to:'connector',inReplyTo:id}}]},id);
  assert.equal(r.count,1); assert.equal(r.messages[0].value.inReplyTo,id);
});

for (const status of [401,403,404,502,503]) {
  test('upstream HTTP '+status+' remains unverified with sanitized status',async()=>{
    const correlation='e55d90a3-0571-4ac9-915f-fef7b2a25f39';
    const r=await invoke(null,correlation,Object.assign(new Error('internal detail'),{httpStatus:status,payload:{private:'never return'}}));
    assert.equal(r.status,'INBOX_NOT_VERIFIED');
    assert.equal(r.decision,'INBOX_UPSTREAM_UNAVAILABLE');
    assert.equal(r.messages,null);
    assert.equal(r.completeness,'UNKNOWN');
    assert.equal(r.upstreamHttpStatus,status);
    assert.equal(r.requestedCorrelationId,correlation);
    assert.ok(!JSON.stringify(r).includes('internal detail'));
    assert.ok(!JSON.stringify(r).includes('never return'));
  });
}
test('transport failure without HTTP status stays unknown',async()=>{
  const r=await invoke(null,undefined,new Error('timeout'));
  assert.equal(r.status,'INBOX_NOT_VERIFIED');
  assert.equal(r.messages,null);
  assert.equal(r.upstreamHttpStatus,null);
});

test('unverified historical ACK is readable but cannot reconcile durable state',async()=>{
  const id='e55d90a3-0571-4ac9-915f-fef7b2a25f39';
  const r=await invoke({recipientBound:true,senderVerification:'UNVERIFIED',changes:[
    {value:{kind:'agent-ack',to:'connector',from:{agent:'king-kong'},inReplyTo:id,verified:true}}
  ]},id);
  assert.equal(r.status,'OK');
  assert.equal(r.count,1);
  assert.equal(r.senderVerification,'UNVERIFIED');
  assert.equal(r.messages[0].value.verified,false);
  assert.equal(r.mailbox.reconciliationStatus,'AUTHENTICATED_RECEIPT_REQUIRED');
  assert.equal(r.mailbox.outboundForCorrelation.length,0);
});
test('verified-only read is unavailable without authenticated receipt contract',async()=>{
  const id='3e87547a-f80a-49b8-b651-fefb5d42a965';
  const r=await invoke({recipientBound:true,changes:[
    {value:{kind:'agent-message',to:'connector',inReplyTo:id,verified:true}}
  ]},id,undefined,true);
  assert.equal(r.status,'INBOX_NOT_VERIFIED');
  assert.equal(r.decision,'AUTHENTICATED_RECEIPT_REQUIRED');
  assert.equal(r.messages,null);
});

test('broadcast and non-string recipients do not enter diagnostic inbox',async()=>{
  const r=await invoke({recipientBound:true,changes:[
    {value:{kind:'agent-ack',to:'fleet',verified:true}},
    {value:{kind:'agent-ack',to:['connector'],verified:true}},
    {value:{kind:'agent-ack',to:'connector',verified:true}}
  ]});
  assert.equal(r.count,1);
  assert.equal(r.messages[0].value.verified,false);
});
test('verified receipt read returns metadata only and distinguishes execution',async()=>{
  const id='3e87547a-f80a-49b8-b651-fefb5d42a965';
  const r=await invoke({recipientBound:true,changes:[]},id,undefined,true,{
    agentMailboxStore:{}, agentMailboxPersisted:fn=>({persisted:true,value:fn()}),
    reconcileAgentMailbox:(_store,_messages,filter)=>{
      assert.equal(filter,id);
      return {persisted:true,inboundCount:0,outbound:[{messageId:'a'.repeat(32),to:'copilot-prime',state:'ACKED',
        correlationId:id,body:'private message',ackedAtUtc:'2026-12-30T20:47:55Z',receiptJws:'private token'}]};
    }
  });
  assert.equal(r.decision,'AUTHENTICATED_RECEIPT');
  assert.equal(r.receiptCount,1);
  assert.equal(r.receipts[0].correlationId,id);
  assert.equal(r.executionVerified,false);
  assert.ok(!JSON.stringify(r).includes('private'));
});
