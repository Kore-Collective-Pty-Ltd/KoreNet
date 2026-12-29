const test=require('node:test');
const assert=require('node:assert/strict');
const {goLiveRead,goLiveExecutionRequirements,entraProvisioningRequirements}=require('../dist/goliveRead.js');
const corr='11111111-1111-4111-8111-111111111111';
const rpc=value=>({jsonrpc:'2.0',result:{content:[{type:'text',text:JSON.stringify({correlationId:corr,...value})}]}});
test('GO LIVE readiness does not promote healthy service into armed or approved release',async()=>{
  const calls=[];
  const read=await goLiveRead('golive.readiness',{},corr,async(tool,args)=>{calls.push([tool,args]);return rpc({verdict:'UNKNOWN',ready:false});});
  assert.deepEqual(calls,[['golive.getGoLiveReadiness',{}]]);
  assert.equal(read.armed,null);
  assert.equal(read.releaseDecision,'NOT_ASSESSED');
  await assert.rejects(goLiveRead('golive.readiness',{},corr,async()=>rpc({verdict:'READY',ready:true,armed:false,killSwitchArmed:false})));
});
test('rollout health rejects a service mismatch or invalid arguments and zero replicas are not healthy',async()=>{
  const payload={service:'gateway',image:'registry/gateway:fixture',desiredReplicas:0,readyReplicas:0,updatedReplicas:0,availableReplicas:0,healthy:true};
  assert.equal((await goLiveRead('golive.rollout_health',{service:'gateway'},corr,async()=>rpc(payload))).healthy,false);
  await assert.rejects(goLiveRead('golive.rollout_health',{service:'bob'},corr,async()=>rpc(payload)));
  await assert.rejects(goLiveRead('golive.rollout_health',{service:'../other'},corr,async()=>{throw Error('must not call')}));
});
test('GO LIVE and Entra requirements never claim release or grant',()=>{
  const r=goLiveExecutionRequirements(),e=entraProvisioningRequirements();
  assert.equal(r.executionTool,'executor.execute'); assert.equal(r.executionAttempted,false);
  assert.match(r.fullKorsViaChatGPT,/NOT_PERMITTED/);
  assert.equal(e.currentGrant,'NOT_VERIFIED'); assert.equal(e.selfProvisioning,'PROHIBITED');
});
