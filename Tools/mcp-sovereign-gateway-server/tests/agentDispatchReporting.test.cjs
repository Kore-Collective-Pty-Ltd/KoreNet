const test=require('node:test'); const assert=require('node:assert/strict'); const fs=require('node:fs'); const path=require('node:path'); const ts=require('typescript'); const vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../src/index.ts'),'utf8');
const ast=ts.createSourceFile('index.ts',source,ts.ScriptTarget.Latest,true);
const fn=ast.statements.find(n=>ts.isFunctionDeclaration(n)&&n.name?.text==='agentsAsk');assert.ok(fn);
const js=ts.transpileModule(fn.getText(ast),{compilerOptions:{target:ts.ScriptTarget.ES2022}}).outputText;
const corr='12345678-1234-4123-8123-123456789abc';
async function invoke(mail,plan,options={}){
 let record=options.existing?{messageId:'id'}:undefined,mailCalls=0,planCalls=0;
 const ctx={
 GATE_AGENT_DISPATCH:'confirm:', confirmationDigest:()=> 'digest', gateRequired:()=>({gated:true}),
 toolResult:(...args)=>({decision:args[4],result:args[6]}), agentMailKey:()=> 'key',
 buildAgentMailValue:()=>({}), agentMailboxMessageId:()=> 'id',agentMailSlug:x=>x,
 agentMailboxPersisted:fn=>{try{return {persisted:true,value:fn()}}catch{return {persisted:false,value:null}}},
 agentMailboxStore:{get:()=>record},agentDispatchIntentStore:{create:()=>({})},
 upsertAgentMailMessage:(_store,opts)=>{
   if(options.failPersist&&opts.state==='DELIVERED')throw Error('write failed');
   const duplicate=!!record;
   record={...opts,messageId:'id',feedHttpStatus:opts.feedHttpStatus??null,state:opts.state};
   return {persisted:true,record,duplicate};
 },
 AGENT_MAIL_NAMESPACE:'agent-mail',CHATGPT_KOREID:'connector',questConfigured:()=>true,
 agentMailPost:async()=>{mailCalls++;if(mail instanceof Error)throw mail;return {httpStatus:mail,payload:{}};},
 benjiiDelegateSignedRequest:async()=>{planCalls++;if(plan instanceof Error)throw plan;return {httpStatus:plan,payload:{status:'RESPONDED',dispatchedTo:'spoof',recipientAcknowledged:true,workerAccepted:true,executionVerified:true,completed:true,planId:'p'}};},
 benjiiDelegateRequest:async()=>{throw Error('unexpected fallback');},
 };
 const result=await vm.runInNewContext(js+'\n agentsAsk('+JSON.stringify(corr)+',"benjii-prime","hello","confirm:benjii-prime:digest")',ctx);
 return {result,mailCalls,planCalls,record};
}
for(const mail of [502,Error('timeout')]){
 test('ambiguous or failed feed never submits a plan '+String(mail),async()=>{
  const {result:r,mailCalls,planCalls}=await invoke(mail,200);
  assert.equal(mailCalls,1);assert.equal(planCalls,0);
  assert.equal(r.decision,'DISPATCH_RECONCILIATION_REQUIRED');
  assert.equal(r.result.recipientAcknowledged,false);assert.equal(r.result.executionVerified,false);
 });
}
for(const [plan,accepted,decision] of [
 [200,true,'DELEGATED_DISPATCH'],
 [503,false,'MAILBOX_ACCEPTED_ORCHESTRATION_UNVERIFIED'],
 [Error('timeout'),false,'MAILBOX_ACCEPTED_ORCHESTRATION_UNVERIFIED'],
 [Object.assign(Error('forbidden'),{httpStatus:403}),false,'GATED_QUEST_REJECTED'],
]){
 test('durable mailbox and orchestration evidence stay separate '+String(plan),async()=>{
  const {result:r,mailCalls,planCalls,record}=await invoke(200,plan);
  assert.equal(mailCalls,1);assert.equal(planCalls,1);
  assert.equal(record.state,'DELIVERED');assert.equal(record.feedHttpStatus,200);
  assert.equal(r.decision,decision);assert.equal(r.result.dispatchedTo,'benjii-prime');
  assert.equal(r.result.targetAgent,'benjii-prime');assert.equal(r.result.orchestrationAccepted,accepted);
  assert.equal(r.result.recipientAcknowledged,false);assert.equal(r.result.workerAccepted,false);assert.equal(r.result.executionVerified,false);
  assert.equal(r.result.dispatchStatus,'MAILBOX_ACCEPTED');assert.equal(r.result.completed,undefined);
 });
}
test('successful HTTP feed with failed durable receipt requires reconciliation',async()=>{
 const {result:r,mailCalls,planCalls}=await invoke(200,200,{failPersist:true});
 assert.equal(mailCalls,1);assert.equal(planCalls,0);
 assert.equal(r.decision,'DISPATCH_RECONCILIATION_REQUIRED');
});
test('existing intent never dispatches twice',async()=>{
 const {result:r,mailCalls,planCalls}=await invoke(200,200,{existing:true});
 assert.equal(mailCalls,0);assert.equal(planCalls,0);assert.equal(r.decision,'DISPATCH_RECONCILIATION_REQUIRED');
});
