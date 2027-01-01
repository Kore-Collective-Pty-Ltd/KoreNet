const test=require('node:test');
const assert=require('node:assert/strict');
const {projectCommandTower}=require('../dist/commandTowerRead.js');
const corr='12345678-1234-4123-8123-123456789abc';
const requirements={classification:'PRODUCTION_EXECUTOR_CONTRACT',executionAttempted:false,accessModes:{delegatedIdentityVerified:true,read:{scopePresent:true},write:{scopePresent:true},execute:{scopePresent:false,state:'NOT_ENABLED'}}};
const ready={classification:'BOB_MTLS_READINESS_RESPONSE',correlationId:corr,executionAttempted:false,transportAndRegistryReady:true,runbooks:[{runbookId:'RB-ARGO-RECONCILIATION-CONTROL-001',executable:true}]};
test('projects actual scope and readiness without an entitlement claim',()=>{
 const p=projectCommandTower({correlationId:corr,sections:[]},ready,requirements,corr);
 assert.equal(p.execution.transportAndRegistry,'OBSERVED_READY');
 assert.equal(p.execution.delegatedExecute,'NOT_PRESENT');
 assert.equal(p.execution.operatorEntitlement,'NOT_VERIFIED');
 assert.equal(p.execution.executionAttempted,false);
 assert.equal(p.convergence,null);
});
test('nested source errors, duplicate rows and missing observations fail closed',()=>{
 const p=projectCommandTower({correlationId:corr,sections:[{name:'payments.metrics',status:'RESPONSE_RECEIVED',result:{metrics:{httpStatus:401}}},{name:'vaults.status',status:'RESPONSE_RECEIVED',result:{ok:true}},{name:'vaults.status',status:'RESPONSE_RECEIVED',result:{ok:true}}]},null,null,corr);
 assert.equal(p.sections.find(x=>x.name==='payments.metrics').status,'ERROR');
 assert.equal(p.sections.find(x=>x.name==='vaults.status').status,'UNAVAILABLE');
 assert.equal(p.execution.delegatedRead,'NOT_VERIFIED');
});
test('readiness with another correlation or execution attempted is not valid',()=>{
 for(const r of [{...ready,correlationId:'wrong'},{...ready,executionAttempted:true}]){
  assert.equal(projectCommandTower(null,r,requirements,corr).execution.transportAndRegistry,'NOT_VERIFIED');
 }
});
test('convergence missing registry is distinct from unavailable',()=>{
 const p=projectCommandTower({correlationId:corr,sections:[{name:'gateways.convergence',status:'RESPONSE_RECEIVED',result:{classification:'CATALOGUE_PARITY_NOT_DEPLOYMENT_EVIDENCE',missing:['sql','sql']}}]},ready,requirements,corr);
 assert.deepEqual(p.convergence,{missing:['sql']});
});

test('entitlement assignment is limited to caller, exact resource, and enabled role',()=>{
 const {projectCallerAssignment,EXECUTION_RESOURCE_APP_ID,EXECUTION_RESOURCE_ROLE}=require('../dist/entraEntitlement.js');
 const role='a0000000-0000-4000-8000-000000000001',resource='a0000000-0000-4000-8000-000000000002',caller='a0000000-0000-4000-8000-000000000003';
 const sp={id:resource,appId:EXECUTION_RESOURCE_APP_ID,appRoles:[{id:role,value:EXECUTION_RESOURCE_ROLE,isEnabled:true}],appRoleAssignedTo:[{resourceId:resource,appRoleId:role,principalId:'different-principal'}]};
 assert.equal(projectCallerAssignment({value:[sp]},caller),'NO_DIRECT_MATCH_IN_RETURNED_PAGE');
 assert.equal(projectCallerAssignment({value:[{...sp,appRoleAssignedTo:[{resourceId:resource,appRoleId:role,principalId:caller}]}]},caller),'DIRECT_ASSIGNMENT_OBSERVED');
 assert.equal(projectCallerAssignment({value:[{...sp,appRoleAssignedTo:[{resourceId:'wrong',appRoleId:role,principalId:caller}]}]},caller),'NO_DIRECT_MATCH_IN_RETURNED_PAGE');
});
