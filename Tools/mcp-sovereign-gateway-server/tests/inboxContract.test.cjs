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
const js = ts.transpileModule(fn.getText(ast), {compilerOptions:{target:ts.ScriptTarget.ES2022}}).outputText;
function invoke(payload, filter, failure) {
  const context = {AGENT_MAIL_NAMESPACE:'agent-mail', questConfigured:()=>true, benjiiDelegateGet:async()=>{ if (failure) throw failure; return {payload}; },
    toolResult:(...args)=>({decision:args[4],...args[6]}),
    connectorAddrs:()=>new Set(['connector']),
    agentMailRecipient:c=>c?.value?.to==='connector'?'connector':null,
    agentMailboxPersisted:()=>({persisted:false,value:null}),
    agentMailboxStore:{},
    reconcileAgentMailbox:()=>null,
    agentMailboxSummary:()=>({persisted:false}),
    z:require('zod').z};
  return vm.runInNewContext(js+'\n agentsInbox("request", filter, 20, false)', {...context,filter});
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
  const r=await invoke({recipientBound:true,changes:[{value:{to:'other',inReplyTo:id}},{value:{to:'connector',inReplyTo:'other'}},{value:{to:'connector',inReplyTo:id}}]},id);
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
