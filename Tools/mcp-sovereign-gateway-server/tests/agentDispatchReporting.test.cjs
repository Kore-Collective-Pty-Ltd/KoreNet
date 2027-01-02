const test=require('node:test'); const assert=require('node:assert/strict'); const fs=require('node:fs'); const path=require('node:path'); const ts=require('typescript'); const vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../src/index.ts'),'utf8');
const ast=ts.createSourceFile('index.ts',source,ts.ScriptTarget.Latest,true);
const fn=ast.statements.find(n=>ts.isFunctionDeclaration(n)&&n.name?.text==='agentsAsk');assert.ok(fn);
const js=ts.transpileModule(fn.getText(ast),{compilerOptions:{target:ts.ScriptTarget.ES2022}}).outputText;
function invoke(mail,plan,durable=true,existing=false){
const ctx = {
 GATE_AGENT_DISPATCH:'confirm:', confirmationDigest:()=> 'digest', gateRequired:()=>({gated:true}),
 toolResult:(...args)=>({decision:args[4],result:args[6]}), agentMailKey:()=> 'key',
 buildAgentMailValue:()=>({}), agentMailboxMessageId:()=> 'id',agentMailSlug:x=>x,
 agentMailboxPersisted:(operation)=>({persisted:true,value:operation()}),
 agentMailboxStore:{get:()=>existing ? {state:"QUEUED"} : null},agentDispatchIntentStore:{create:()=>({})},upsertAgentMailMessage:(_store,entry)=>({persisted:entry.state==='DELIVERED'?durable:true,record:{state:entry.state},duplicate:false}),AGENT_MAIL_NAMESPACE:'agent-mail',
 CHATGPT_KOREID:'connector',questConfigured:()=>true,
 agentMailPost:async()=>{if(existing)assert.fail("unexpected replay");if(mail instanceof Error)throw mail;return {httpStatus:mail,payload:{}};},
 benjiiDelegateSignedRequest:async()=>{if(!durable)throw Error('unexpected orchestration after failed durable delivery');if(plan instanceof Error)throw plan;return {httpStatus:plan,payload:{status:'RESPONDED',dispatchedTo:'spoof',recipientAcknowledged:true,executionVerified:true,planId:'p'}};},
 benjiiDelegateRequest:async()=>{throw Error('unexpected fallback');},
};
return vm.runInNewContext(js+'\n agentsAsk("2987038a-a238-435b-9cc6-6bf77375da3d","benjii-prime","hello","confirm:benjii-prime:digest")',ctx);
}
for(const [mail,plan,written,accepted,decision] of [
 [502,200,false,false,'DISPATCH_RECONCILIATION_REQUIRED'],
 [Error('timeout'),200,false,false,'DISPATCH_RECONCILIATION_REQUIRED'],
 [200,200,true,true,'DELEGATED_DISPATCH'],
 [200,503,true,false,'MAILBOX_ACCEPTED_ORCHESTRATION_UNVERIFIED'],
 [502,Error('timeout'),false,false,'DISPATCH_RECONCILIATION_REQUIRED'],
 [200,Object.assign(Error('forbidden'),{httpStatus:403}),true,false,'GATED_QUEST_REJECTED'],
]){
 test('mailbox and orchestration evidence stay separate '+String(mail)+' '+String(plan),async()=>{
 const r=await invoke(mail,plan);
 assert.equal(r.decision,decision); if(!written){assert.equal(r.result.dispatchState,'OUTCOME_UNKNOWN');assert.equal(r.result.recipientAcknowledged,false);assert.equal(r.result.executionVerified,false);return;} assert.equal(r.result.dispatchedTo,written?'benjii-prime':null);
 assert.equal(r.result.targetAgent,'benjii-prime');assert.equal(r.result.orchestrationAccepted,accepted);
 assert.equal(r.result.recipientAcknowledged,false);assert.equal(r.result.executionVerified,false);
 assert.equal(r.result.dispatchStatus,written?'MAILBOX_ACCEPTED':'MAILBOX_WRITE_UNVERIFIED');
 });
}

test('accepted mailbox without durable persistence never starts orchestration',async()=>{
 const r=await invoke(200,200,false);
 assert.equal(r.decision,'DISPATCH_RECONCILIATION_REQUIRED');
 assert.equal(r.result.dispatchState,'OUTCOME_UNKNOWN');
 assert.equal(r.result.delivery.agentMail.mailboxPersisted,false);
 assert.equal(r.result.recipientAcknowledged,false);
 assert.equal(r.result.executionVerified,false);
});

test('existing intent requires reconciliation before any new submission',async()=>{
 const r=await invoke(200,200,true,true);
 assert.equal(r.decision,'DISPATCH_RECONCILIATION_REQUIRED');
 assert.equal(r.result.dispatchState,'OUTCOME_UNKNOWN');
 assert.equal(r.result.executionVerified,false);
 assert.equal(r.result.delivery,undefined);
});
