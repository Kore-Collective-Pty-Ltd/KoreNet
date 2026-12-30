const test=require('node:test');
const assert=require('node:assert/strict');
const {createHash,generateKeyPairSync,sign}=require('node:crypto');
const {validateExecutionRequest,executeGovernedOperation}=require('../dist/executorExecute.js');
const tenant='c44685be-fd01-4433-a3b6-c46d3e11b82c';
const oid='11111111-1111-4111-8111-111111111111',client='22222222-2222-4222-8222-222222222222',corr='33333333-3333-4333-8333-333333333333';
const runbookId='RB-ARGO-RECONCILIATION-CONTROL-001';
const now=Date.now();
const {publicKey,privateKey}=generateKeyPairSync('rsa',{modulusLength:2048});
function canon(x){if(Array.isArray(x))return '['+x.map(canon).join(',')+']';if(x!==null&&typeof x==='object')return '{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canon(x[k])).join(',')+'}';return JSON.stringify(x);}
function fixture(){
  const caller={authenticationMethod:'entra-oauth',verifiedClaims:{tid:tenant,oid,azp:client,scp:'KoreNet.Read KoreNet.Write KoreNet.Execute',exp:Math.floor(now/1000)+120},authenticatedPrincipal:'synthetic'};
  const parameters={action:'SUSPEND',expectedSnapshotSha256:'a'.repeat(64),execute:true,executionIntentObject:{runbookId,requestedAction:'SUSPEND_ARGO_RECONCILIATION',movesMoney:false,financialExecution:false,verificationOnly:false}};
  const digest=createHash('sha256').update(canon(parameters)).digest('hex');
  const envelope={version:1,algorithm:'RS256',authorityId:'fixture',authorityRole:'operator',sourceChannel:'test',runbookId,correlationId:corr,parametersSha256:digest,nonce:'syntheticnonce01234567',issuedAt:new Date(now-1000).toISOString(),expiresAt:new Date(now+90000).toISOString()};
  const approvalEnvelope={...envelope,signature:sign('sha256',Buffer.from(canon(envelope)),privateKey).toString('base64')};
  const request={runbookId,correlationId:corr,parameters,confirmationPhrase:'CONFIRM RUNBOOK EXECUTION: '+runbookId,approvalEnvelope};
  const grant={tenantId:tenant,operatorOid:oid,clientId:client,runbookId,correlationId:corr,parametersSha256:digest,authorityId:'fixture',authorityRole:'operator',sourceChannel:'test',publicKeyPem:publicKey.export({type:'spki',format:'pem'}).toString(),expiresAt:new Date(now+120000).toISOString()};
  return {caller,request,policy:{version:1,grants:[grant]}};
}
test('valid exact signed request is validated without performing execution',()=>{
  const f=fixture();assert.deepEqual(validateExecutionRequest(f.request,f.caller,f.policy,now),f.request);
});
test('missing scope, shared bearer, wrong client and duplicate policy reject',()=>{
  const f=fixture();
  for(const caller of [{...f.caller,authenticationMethod:'shared-bearer'},{...f.caller,verifiedClaims:{...f.caller.verifiedClaims,scp:'KoreNet.Read KoreNet.Write'}},{...f.caller,verifiedClaims:{...f.caller.verifiedClaims,azp:oid}}])
    assert.throws(()=>validateExecutionRequest(f.request,caller,f.policy,now));
  assert.throws(()=>validateExecutionRequest(f.request,f.caller,{version:1,grants:[...f.policy.grants,...f.policy.grants]},now));
});
test('parameter tampering, invalid signature, financial intent, expiry and wrong confirmation reject',()=>{
  const f=fixture();
  for(const request of [
    {...f.request,parameters:{...f.request.parameters,expectedSnapshotSha256:'b'.repeat(64)}},
    {...f.request,approvalEnvelope:{...f.request.approvalEnvelope,signature:'aW52YWxpZA=='}},
    {...f.request,parameters:{...f.request.parameters,executionIntentObject:{...f.request.parameters.executionIntentObject,movesMoney:true}}},
    {...f.request,confirmationPhrase:'CONFIRM'},
    {...f.request,approvalEnvelope:{...f.request.approvalEnvelope,expiresAt:new Date(now-1).toISOString()}}
  ])assert.throws(()=>validateExecutionRequest(request,f.caller,f.policy,now));
});
test('disabled execution rejects before resolving policy or network',async t=>{
  const old=process.env.KORENET_BOB_EXECUTE_ENABLED;
  t.after(()=>{if(old===undefined)delete process.env.KORENET_BOB_EXECUTE_ENABLED;else process.env.KORENET_BOB_EXECUTE_ENABLED=old;});
  delete process.env.KORENET_BOB_EXECUTE_ENABLED;
  await assert.rejects(executeGovernedOperation(fixture().request),/not enabled/);
});
