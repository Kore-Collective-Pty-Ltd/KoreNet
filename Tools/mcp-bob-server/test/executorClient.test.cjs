const { test } = require('node:test');
const assert = require('node:assert/strict');
const { prepareArgoChange } = require('../dist/argoOperations');
const { executeOperations, validateExecution, executorRequestTimeout } = require('../dist/executorClient');
const { promotionRunbookId } = require('../dist/operationsRuntime');
const correlationId = '23841fca-d342-43d6-ad64-efbc0816bfce';
function request() {
  const proposal = prepareArgoChange({ action: 'SUSPEND', expectedSnapshotSha256: 'a'.repeat(64) }, correlationId);
  return { runbookId: proposal.runbookId, parameters: proposal.parameters, confirmationPhrase: proposal.confirmationPhrase, correlationId,
    approvalEnvelope: { version: 1, algorithm: 'RS256', authorityId: 'test-authority', authorityRole: 'operator', sourceChannel: 'test',
      runbookId: proposal.runbookId, correlationId, parametersSha256: 'b'.repeat(64), nonce: 'testnonce0123456789',
      issuedAt: new Date().toISOString(), expiresAt: new Date(Date.now()+60000).toISOString(), signature: 'test-only-not-a-real-signature' } };
}
test('validates exact scope and approval binding without asserting signature authenticity', () => {
  assert.equal(validateExecution(request()).parameters.action, 'SUSPEND');
  assert.throws(()=>validateExecution({...request(), confirmationPhrase:'yes'}));
  const expired=request(); expired.approvalEnvelope.expiresAt='2020-01-01T00:00:00.000Z';
  assert.throws(()=>validateExecution(expired));
  const arbitrary=request(); arbitrary.parameters.namespace='default';
  assert.throws(()=>validateExecution(arbitrary));
});
test('registered handler receives the original signed request exactly once', async () => {
  const calls=[]; const input=request();
  const connection={call:async(name,args)=>{calls.push({name,args});return name==='runbooks_listRegistered'
    ? {content:[{type:'text',text:JSON.stringify({runbooks:[{runbookId:input.runbookId,executable:true,disabledForExecution:false}]})}]}
    : {content:[{type:'text',text:'execution result'}]};},close:async()=>{}};
  await executeOperations(input,async()=>connection);
  assert.equal(calls.length,2);
  assert.deepEqual(calls[1].args.approvalEnvelope,input.approvalEnvelope);
  assert.deepEqual(calls[1].args.parameters,input.parameters);
});
test('missing handler blocks before submission', async () => {
  const calls=[];
  const result=await executeOperations(request(),async()=>({call:async(name)=>{calls.push(name);return {content:[{type:'text',text:'{"runbooks":[]}'}]};},close:async()=>{}}));
  assert.equal(result.status,'BLOCKED'); assert.deepEqual(calls,['runbooks_listRegistered']);
});
test('ambiguous submission is UNKNOWN and never retried', async () => {
  let submissions=0; const input=request();
  const result=await executeOperations(input,async()=>({call:async(name)=>{
    if(name==='runbooks_listRegistered')return {content:[{type:'text',text:JSON.stringify({runbooks:[{runbookId:input.runbookId,executable:true}]})}]};
    submissions++; throw new Error('transport timeout');
  },close:async()=>{}}));
  assert.equal(result.status,'UNKNOWN'); assert.equal(submissions,1); assert.equal(result.automaticRetry,false);
});
test('release transport budget covers release and recovery without extending discovery waits', () => {
  const parameters = {execute:true,targetRevision:'a'.repeat(40),rollbackRevision:'b'.repeat(40),
    preExistingUnavailableDeployments:[],timeoutSeconds:1200,
    executionIntentObject:{runbookId:promotionRunbookId,requestedAction:'RELEASE_KORENET_UMBRELLA_IMMUTABLE_SHA',movesMoney:false,financialExecution:false,verificationOnly:false}};
  for(const timeoutSeconds of [300,1200,1800]){
    assert.equal(executorRequestTimeout('runbooks_execute',{runbookId:promotionRunbookId,parameters:{...parameters,timeoutSeconds}}),(2*timeoutSeconds+120)*1000);
  }
  assert.equal(executorRequestTimeout('runbooks_listRegistered',{}),30000);
  assert.equal(executorRequestTimeout('runbooks_execute',request()),840000);
  assert.throws(()=>executorRequestTimeout('runbooks_execute',{runbookId:promotionRunbookId,parameters:{...parameters,timeoutSeconds:1801}}));
});