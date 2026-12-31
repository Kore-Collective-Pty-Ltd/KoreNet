const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const ts = require('typescript');
const fs = require('node:fs');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../src/index.ts'), 'utf8');
const ast = ts.createSourceFile('index.ts', source, ts.ScriptTarget.Latest, true);
const fn = ast.statements.find(n => ts.isFunctionDeclaration(n) && n.name?.text === 'agentsAsk');
assert.ok(fn);
const js = ts.transpileModule(fn.getText(ast), {compilerOptions:{target:ts.ScriptTarget.ES2022}}).outputText;
const cid = '29047744-de6a-4213-a6bd-8fbfd79606e4';
const mid = 'a'.repeat(32);
const phrase = 'CONFIRM FLEET AGENT DISPATCH: benjii-prime:test';
function setup(overrides = {}) {
  const calls = [];
  const mailbox = new Map();
  const intents = new Set();
  const ctx = {
    GATE_AGENT_DISPATCH: 'CONFIRM FLEET AGENT DISPATCH: ',
    confirmationDigest: ()=>'test', gateRequired: ()=>({status:'AWAITING_CONFIRMATION'}),
    toolResult: (...args)=>({decision:args[4],...args[6]}),
    questConfigured:()=>true, agentMailboxStore:{get:id=>mailbox.get(id)},
    agentDispatchIntentStore:{create(id){if(intents.has(id))throw Error('reserved');intents.add(id);}},
    agentMailboxPersisted(fn){try{return {persisted:true,value:fn()};}catch{return {persisted:false,value:null};}},
    upsertAgentMailMessage(_store, opts){calls.push(opts.state);const record={...opts,messageId:mid};const duplicate=mailbox.has(mid);mailbox.set(mid,record);return {persisted:true,record,duplicate};},
    agentMailKey:()=> 'key', agentMailboxMessageId:()=>mid,
    buildAgentMailValue: opts=>({...opts}), CHATGPT_KOREID:'connector',
    agentMailPost: async()=>{calls.push('mail');return {httpStatus:200,payload:{ok:true}};},
    benjiiDelegateSignedRequest: async(_path,body)=>{calls.push('plan');return {httpStatus:200,payload:{
      planId:'BENJII-PLAN-test',correlationId:body.correlation_id,executionVerified:false,
      plan:[{...body.steps[0],status:'DISPATCH_PLAN_ONLY',autoExecutable:false}],
    }};}, ...overrides
  };
  const run = (confirmation=phrase, message='diagnose') => vm.runInNewContext(js+
    '\n agentsAsk(cid,"benjii-prime",message,confirmation)',{...ctx,cid,message,confirmation});
  return {run,calls,mailbox,intents};
}
test('confirmation gate precedes any side effect',async()=>{
  const s=setup();assert.equal((await s.run('wrong')).status,'AWAITING_CONFIRMATION');assert.equal(s.calls.length,0);
});
test('auth and durable intent required before network',async()=>{
  const s=setup({questConfigured:()=>false});assert.equal((await s.run()).status,'NOT_SUBMITTED');assert.equal(s.calls.length,0);
});
test('queue then feed then durable acceptance then linked plan, not worker execution',async()=>{
  const s=setup();const r=await s.run();assert.deepEqual(s.calls,['QUEUED','mail','DELIVERED','plan']);
  assert.equal(r.planState,'PLAN_ONLY');assert.equal(r.executionVerified,false);assert.equal(r.workerAccepted,false);assert.equal(r.recipientAcknowledged,false);
  assert.equal(r.orchestrationCorrelationId,cid);assert.equal(r.messageId,mid);
});
test('repeat never reposts or replans',async()=>{
  const s=setup();await s.run();const r=await s.run();assert.equal(r.status,'RECONCILE_REQUIRED');
  assert.equal(s.calls.filter(x=>x==='mail').length,1);assert.equal(s.calls.filter(x=>x==='plan').length,1);
});
test('correlation reservation failure prevents new remote action',async()=>{
  const s=setup({agentDispatchIntentStore:{create(){throw Error('already reserved');}}});
  assert.equal((await s.run()).status,'RECONCILE_REQUIRED');assert.equal(s.calls.length,0);
});
test('mail transport error never creates plan',async()=>{
  const s=setup({agentMailPost:async()=>{throw Error('timeout');}});
  const r=await s.run();assert.equal(r.dispatchState,'OUTCOME_UNKNOWN');assert.equal(r.status,'RECONCILE_REQUIRED');assert.deepEqual(s.calls,['QUEUED','FAILED']);
});
test('legacy shadow plan does not count as healthy orchestration',async()=>{
  const s=setup({benjiiDelegateSignedRequest:async()=>({httpStatus:200,payload:{planId:'old',correlationId:'other',plan:[{kind:'shadow',status:'AUTO_EXECUTABLE_LIVE'}]}})});
  const r=await s.run();assert.equal(r.planState,'CONTRACT_MISMATCH');assert.equal(r.dispatchState,'FEED_ACCEPTED');assert.equal(r.executionVerified,false);
});
test('post-feed persistence failure stops handoff',async()=>{
  const s=setup({upsertAgentMailMessage:(_store,opts)=>({persisted:opts.state==='QUEUED',duplicate:false,record:{messageId:mid}})});
  const r=await s.run();assert.equal(r.status,'RECONCILE_REQUIRED');assert.equal(r.dispatchState,'FEED_ACCEPTED');assert.deepEqual(s.calls,['mail']);
});
