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

const {withGoLiveDiscovery} = require('../dist/goliveRead.js');
const catalogue = { mcpServers: [{server:'payments', description:'Payments'}], timestamp:'preserve' };
const readList = ['golive.getGoLiveReadiness','golive.getDeploymentStatus','golive.getRolloutHealth'];
const listReply = tools => ({jsonrpc:'2.0',id:corr,result:{tools:tools.map(name=>({name}))}});

test('discovery advertises only live listed fixed reads without widening API access',async()=>{
  const output=await withGoLiveDiscovery(catalogue,corr,async signal=>{
    assert.ok(signal instanceof AbortSignal);
    return listReply([...readList,'golive.proposeRolloutRunbook','other.execute']);
  });
  assert.deepEqual(output.mcpServers.map(s=>s.server),['payments','golive']);
  assert.deepEqual(output.goLiveDiscovery.reads,['golive.readiness','golive.deployment_status','golive.rollout_health']);
  assert.equal(output.goLiveDiscovery.executionVerified,false);
  assert.equal(output.goLiveDiscovery.apiListed,false);
  assert.equal(catalogue.mcpServers.length,1);
  assert.equal(output.timestamp,'preserve');
  assert.doesNotMatch(JSON.stringify(output),/proposeRolloutRunbook|other.execute/);
});

test('a catalogue entry alone cannot establish tool visibility or readiness',async()=>{
  const registered={mcpServers:[{server:'golive',description:'existing'}]};
  for(const list of [async()=>listReply(readList),async()=>{throw Error('private failure');}]){
    const output=await withGoLiveDiscovery(registered,corr,list);
    assert.deepEqual(output.mcpServers,registered.mcpServers);
    assert.equal(output.goLiveDiscovery.apiListed,true);
    assert.equal(output.goLiveDiscovery.executionVerified,false);
    assert.doesNotMatch(JSON.stringify(output),/private failure/);
  }
});

test('missing, ambiguous and unbound responses cannot add a server to discovery',async()=>{
  for(const reply of [listReply([]),listReply(readList.slice(1)),listReply([...readList,readList[0]]),
    {...listReply(readList),error:{code:-1}}, {...listReply(readList),id:'other'}, null]){
    const output=await withGoLiveDiscovery(catalogue,corr,async()=>reply);
    assert.deepEqual(output.mcpServers,catalogue.mcpServers);
    assert.notEqual(output.goLiveDiscovery.status,'READ_TOOLS_LISTED');
  }
  await assert.rejects(()=>withGoLiveDiscovery({},corr,async()=>listReply(readList)));
});

test('discovery preserves direct bindings and skips discovery on catalogue errors',async()=>{
  const direct={server:'workiq-onedrive',declaredOnly:true,transport:'direct-session'};
  const input={mcpServers:[direct]};
  const output=await withGoLiveDiscovery(input,corr,async()=>listReply(readList));
  assert.deepEqual(output.mcpServers[0],direct);
  assert.equal(output.mcpServers[1].server,'golive');
  let calls=0;
  for(const failure of [{success:false},{error:'failed'},{isError:true}]){
    await assert.rejects(()=>withGoLiveDiscovery({...input,...failure},corr,async()=>{calls++;return listReply(readList);}));
  }
  assert.equal(calls,0);
});
