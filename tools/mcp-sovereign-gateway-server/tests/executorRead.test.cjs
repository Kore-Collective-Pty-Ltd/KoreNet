const test=require('node:test');
const assert=require('node:assert/strict');
const {summarizeExecutorReadiness,executorRequirements,liveExecutorReadiness}=require('../dist/executorRead.js');
const correlationId='4fdc889b-3e2e-49a9-98f1-f081ae6e887c';
const tenantId='c44685be-fd01-4433-a3b6-c46d3e11b82c';
const ready={tenantId,correlationId,executionAttempted:false,ready:true,runbooks:executorRequirements().approvedOperationalRunbooks.map(runbookId=>({runbookId,executable:true})),privateMaterial:'not returned'};
test('readiness is neither operator entitlement nor approval',()=>{
  const r=summarizeExecutorReadiness(ready,correlationId);
  assert.equal(r.transportAndRegistryReady,true);
  assert.equal(r.userExecutionEntitlement,'NOT_VERIFIED');
  assert.equal(r.pnrPreflightVerified,false);
  assert.equal(r.signedApprovalStillRequired,true);
  assert.equal(r.executionAttempted,false);
  assert.equal(JSON.stringify(r).includes('not returned'),false);
});
test('duplicates, missing registrations and upstream refusal cannot become ready',()=>{
  for(const runbooks of [[],[...ready.runbooks,ready.runbooks[0]],ready.runbooks.map(r=>({...r,executable:false}))]){
    assert.equal(summarizeExecutorReadiness({...ready,runbooks},correlationId).transportAndRegistryReady,false);
  }
  assert.equal(summarizeExecutorReadiness({...ready,ready:false},correlationId).transportAndRegistryReady,false);
});
test('reject wrong tenant, correlation or execution claims',()=>{
  for(const p of [{tenantId:'other'},{correlationId:'other'},{executionAttempted:true}]){
    assert.throws(()=>summarizeExecutorReadiness({...ready,...p},correlationId));
  }
});
test('binding disabled fails before any network access',async()=>{
  const old=process.env.KORENET_BOB_READ_ENABLED;
  try{delete process.env.KORENET_BOB_READ_ENABLED;await assert.rejects(liveExecutorReadiness(correlationId),/not enabled/);}
  finally{if(old!==undefined)process.env.KORENET_BOB_READ_ENABLED=old;}
});
