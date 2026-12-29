const test=require('node:test');
const assert=require('node:assert/strict');
const {gatewayExecutionCaller,isGatewayExecutionPrincipal,gatewayExecutionHttpAllowed}=require('../dist/gatewayExecutionAuth.js');
const client='11111111-1111-4111-8111-111111111111',oid='22222222-2222-4222-8222-222222222222';
const env={ENTRA_TENANT_ID:'c44685be-fd01-4433-a3b6-c46d3e11b82c',BOB_GATEWAY_EXECUTION_ENABLED:'true',BOB_GATEWAY_EXECUTION_CLIENT_ID:client,BOB_GATEWAY_EXECUTION_PRINCIPAL_OID:oid};
const claims={azp:client,oid,roles:['KoreNet.Bob.Execute'],exp:100};
test('only configured dedicated app principal with execution role is accepted',()=>{
  assert.equal(gatewayExecutionCaller(claims,env,90),true);
  assert.equal(isGatewayExecutionPrincipal(claims,env),true);
  for(const c of [undefined,{...claims,oid:client},{...claims,azp:oid},{...claims,roles:['KoreNet.Read']},{...claims,scp:'KoreNet.Execute'},{...claims,exp:90},{...claims,nbf:91}])
    assert.equal(gatewayExecutionCaller(c,env,90),false);
  assert.equal(gatewayExecutionCaller(claims,{...env,BOB_GATEWAY_EXECUTION_ENABLED:'false'},90),false);
  assert.equal(gatewayExecutionCaller(claims,{...env,ENTRA_TENANT_ID:'wrong'},90),false);
  assert.equal(isGatewayExecutionPrincipal({...claims,roles:[]},env),true);
});

test('each HTTP tool call requires its own execution principal, including batches',()=>{
  const restricted={method:'tools/call',params:{name:'bob_executeGatewayOperations'}};
  const legacy={method:'tools/call',params:{name:'bob_executeOperations'}};
  assert.equal(gatewayExecutionHttpAllowed(restricted,false,false),false);
  assert.equal(gatewayExecutionHttpAllowed(restricted,true,true),true);
  assert.equal(gatewayExecutionHttpAllowed(legacy,true,true),false);
  assert.equal(gatewayExecutionHttpAllowed(legacy,false,false),true);
  assert.equal(gatewayExecutionHttpAllowed([legacy,restricted],true,true),false);
});
