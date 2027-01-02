const test=require('node:test'); const assert=require('node:assert/strict'); const fs=require('node:fs'); const path=require('node:path'); const ts=require('typescript'); const vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../src/index.ts'),'utf8');
const ast=ts.createSourceFile('index.ts',source,ts.ScriptTarget.Latest,true);
const fn=ast.statements.find(n=>ts.isFunctionDeclaration(n)&&n.name?.text==='agentsAsk');assert.ok(fn);
const js=ts.transpileModule(fn.getText(ast),{compilerOptions:{target:ts.ScriptTarget.ES2022}}).outputText;
function invoke(mail,plan,failPersist=false){
let plans=0;
const ctx = {
 GATE_AGENT_DISPATCH:'confirm:', confirmationDigest:()=> 'digest', gateRequired:()=>({gated:true}),
 toolResult:(...args)=>({decision:args[4],result:args[6]}), agentMailKey:()=> 'key',
 buildAgentMailValue:()=>({}), agentMailboxMessageId:()=> 'id',agentMailSlug:x=>x,
 agentMailboxPersisted:fn=>({persisted:true,value:fn()}),
 agentMailboxStore:{get:()=>null},agentDispatchIntentStore:{create:()=>({})},upsertAgentMailMessage:(_store,input)=>({persisted:!(failPersist&&input.state==='DELIVERED'),record:{state:input.state}}),AGENT_MAIL_NAMESPACE:'agent-mail',
 CHATGPT_KOREID:'connector',questConfigured:()=>true,
 agentMailPost:async()=>{if(mail instanceof Error)throw mail;return {httpStatus:mail,payload:{}};},
 benjiiDelegateSignedRequest:async()=>{plans++;if(plan instanceof Error)throw plan;return {httpStatus:plan,payload:{status:'RESPONDED',dispatchedTo:'spoof',recipientAcknowledged:true,executionVerified:true,planId:'p'}};},
 benjiiDelegateRequest:async()=>{throw Error('unexpected fallback');},
};
return vm.runInNewContext(js+'\n agentsAsk("12345678-1234-1234-1234-123456789abc","benjii-prime","hello","confirm:benjii-prime:digest")',ctx).then(r=>({...r,plans}));
}
for(const [mail,plan,written,accepted,decision] of [
 [502,200,false,true,'DISPATCH_RECONCILIATION_REQUIRED'],
 [Error('timeout'),200,false,true,'DISPATCH_RECONCILIATION_REQUIRED'],
 [200,200,true,true,'DELEGATED_DISPATCH'],
 [200,503,true,false,'MAILBOX_ACCEPTED_ORCHESTRATION_UNVERIFIED'],
 [502,Error('timeout'),false,false,'DISPATCH_RECONCILIATION_REQUIRED'],
 [200,Object.assign(Error('forbidden'),{httpStatus:403}),true,false,'GATED_QUEST_REJECTED'],
]){
 test('mailbox and orchestration evidence stay separate '+String(mail)+' '+String(plan),async()=>{
 const r=await invoke(mail,plan);
 assert.equal(r.decision,decision);
 if (!written) {
   assert.equal(r.result.dispatchState,'OUTCOME_UNKNOWN');
   assert.equal(r.plans,0);
 } else {
   assert.equal(r.result.dispatchedTo,'benjii-prime');
   assert.equal(r.result.targetAgent,'benjii-prime');
   assert.equal(r.result.orchestrationAccepted,accepted);
   assert.equal(r.result.dispatchStatus,'MAILBOX_ACCEPTED');
   assert.equal(r.plans,1);
 }
 assert.equal(r.result.recipientAcknowledged,false);
 assert.equal(r.result.executionVerified,false);
 });
}
test('accepted transport without durable delivery update never submits a plan',async()=>{
 const r=await invoke(200,200,true);
 assert.equal(r.decision,'DISPATCH_RECONCILIATION_REQUIRED');
 assert.equal(r.plans,0);
 assert.equal(r.result.recipientAcknowledged,false);
});
