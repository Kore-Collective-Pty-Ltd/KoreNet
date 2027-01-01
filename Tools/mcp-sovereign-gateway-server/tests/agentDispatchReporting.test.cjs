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
const corr = '123e4567-e89b-42d3-a456-426614174000';
async function invoke({mail=200, plan=200, commitFails=false, existing=false, quest=true, confirm='confirm:benjii-prime:digest'}={}) {
  const events = [];
  const store = {get: () => existing ? {messageId:'id'} : undefined};
  const ctx = {
    GATE_AGENT_DISPATCH:'confirm:', confirmationDigest:()=> 'digest', gateRequired:()=>({gated:true}),
    toolResult:(...args)=>({decision:args[4],result:args[6]}), agentMailKey:()=> 'key',
    buildAgentMailValue:()=>({}), agentMailboxMessageId:()=> 'id',
    agentMailboxPersisted: fn => {try{return {persisted:true,value:fn()};}catch{return {persisted:false,value:null};}},
    agentMailboxStore:store, agentDispatchIntentStore:{create:()=>events.push('reserve')},
    upsertAgentMailMessage:(_store,opts)=>{
      events.push(opts.state);
      if(commitFails && opts.state==='DELIVERED')throw Error('disk failure');
      return {persisted:true,duplicate:false,record:{messageId:'id',state:opts.state}};
    },
    CHATGPT_KOREID:'connector', questConfigured:()=>quest,
    agentMailPost:async()=>{events.push('post');if(mail instanceof Error)throw mail;return {httpStatus:mail,payload:{}};},
    benjiiDelegateSignedRequest:async()=>{events.push('plan');if(plan instanceof Error)throw plan;return {httpStatus:plan,payload:{status:'RESPONDED',dispatchedTo:'spoof',recipientAcknowledged:true,workerAccepted:true,executionVerified:true,planId:'p'}};},
    benjiiDelegateRequest:async()=>{throw Error('unexpected fallback');},
  };
  const r = await vm.runInNewContext(js + '\n agentsAsk('+JSON.stringify(corr)+',"benjii-prime","hello",'+JSON.stringify(confirm)+')',ctx);
  return {r,events};
}
for(const [plan,decision,accepted] of [[200,'DELEGATED_DISPATCH',true],[503,'MAILBOX_ACCEPTED_ORCHESTRATION_UNVERIFIED',false],[Object.assign(Error('forbidden'),{httpStatus:403}),'GATED_QUEST_REJECTED',false]]) {
  test('durable transport acceptance precedes plan; no spoofed worker or receipt: '+decision,async()=>{
    const {r,events}=await invoke({plan});
    assert.deepEqual(events,['reserve','QUEUED','post','DELIVERED','plan']);
    assert.equal(r.decision,decision);
    assert.equal(r.result.dispatchedTo,'benjii-prime');
    assert.equal(r.result.dispatchStatus,'MAILBOX_ACCEPTED');
    assert.equal(r.result.orchestrationAccepted,accepted);
    assert.equal(r.result.recipientAcknowledged,false);
    assert.equal(r.result.workerAccepted,false);
    assert.equal(r.result.executionVerified,false);
  });
}
for(const mail of [502,Error('timeout')]) {
  test('uncertain upstream acceptance requires reconciliation, no plan or retry: '+mail,async()=>{
    const {r,events}=await invoke({mail});
    assert.deepEqual(events,['reserve','QUEUED','post','FAILED']);
    assert.equal(r.result.status,'RECONCILE_REQUIRED');
    assert.equal(r.result.executionVerified,false);
    assert.equal(r.result.delivery.agentMail.httpStatus,typeof mail==='number'?mail:null);
  });
}
test('successful transport with failed durable commit does not start plan',async()=>{
  const {r,events}=await invoke({commitFails:true});
  assert.deepEqual(events,['reserve','QUEUED','post','DELIVERED']);
  assert.equal(r.result.status,'RECONCILE_REQUIRED');
  assert.equal(r.result.delivery.agentMail.written,true);
  assert.equal(r.result.delivery.agentMail.mailboxPersisted,false);
  assert.equal(r.result.recipientAcknowledged,false);
});
test('existing intent, absent QUEST or absent confirmation never write or plan',async()=>{
  for(const opts of [{existing:true},{quest:false},{confirm:''}]) {
    const {events}=await invoke(opts);
    assert.deepEqual(events,[]);
  }
});
