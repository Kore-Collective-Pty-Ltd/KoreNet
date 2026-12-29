const test=require('node:test');
const assert=require('node:assert/strict');
const {summarizeExecutorReadiness,executorRequirements,liveExecutorReadiness,gatewayAccessModes}=require('../dist/executorRead.js');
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

const now=1800000000;
const delegatedCaller=(scp,extra={})=>({
  authenticatedPrincipal:'synthetic operator', authenticationMethod:'entra-oauth',
  verifiedClaims:{tid:tenantId,oid:'11111111-1111-1111-1111-111111111111',azp:'22222222-2222-2222-2222-222222222222',exp:now+60,scp,...extra}
});
test('access modes report exact scopes, not entitlement or execution enablement',()=>{
  const both=gatewayAccessModes(delegatedCaller('KoreNet.Read KoreNet.Write'),now);
  assert.equal(both.read.scopePresent,true);
  assert.equal(both.write.scopePresent,true);
  assert.equal(both.execute.scopePresent,false);
  assert.equal(both.execute.state,'NOT_ENABLED');
  assert.equal(both.execute.readinessCredentialMayExecute,false);
  const proposed=gatewayAccessModes(delegatedCaller('KoreNet.Read KoreNet.Write KoreNet.Execute'),now);
  assert.equal(proposed.execute.scopePresent,true);
  assert.equal(proposed.execute.state,'NOT_ENABLED');
  assert.equal(proposed.execute.resourceEntitlement,'NOT_VERIFIED');
  assert.equal(proposed.execute.signedApprovalRequired,true);
});
test('read scope is not write and scope lookalikes are not accepted',()=>{
  const r=gatewayAccessModes(delegatedCaller('KoreNet.Read KoreNet.Write.All KoreNet.Execute.All'),now);
  assert.equal(r.read.scopePresent,true);
  assert.equal(r.write.scopePresent,false);
  assert.equal(r.execute.scopePresent,false);
});
test('shared bearer, wrong tenant, expired/future and app-only claims do not report delegated scope',()=>{
  for(const caller of [undefined,{...delegatedCaller('KoreNet.Read'),authenticationMethod:'shared-bearer'},
      delegatedCaller('KoreNet.Read',{tid:'other'}),delegatedCaller('KoreNet.Read',{exp:now}),
      delegatedCaller('KoreNet.Read',{nbf:now+30}),delegatedCaller(undefined,{roles:['KoreNet.Execute']})]){
    const r=gatewayAccessModes(caller,now);
    assert.equal(r.delegatedIdentityVerified,false);
    assert.equal(r.read.scopePresent,false);
    assert.equal(r.write.scopePresent,false);
    assert.equal(r.execute.scopePresent,false);
    assert.equal(r.execute.state,'NOT_ENABLED');
  }
});
