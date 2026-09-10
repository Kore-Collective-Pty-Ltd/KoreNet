const {test}=require('node:test');
const assert=require('node:assert/strict');
const {prepareFleetPromotion,resolveLatestMain,promotionParametersSchema}=require('../dist/operationsRuntime');
const correlationId='23841fca-d342-43d6-ad64-efbc0816bfce';
function fixture(active=false, owner=true) {
  const metadata=name=>({name,namespace:'argocd',uid:correlationId});
  return async args=>{
    if(args[1]==='deployment'||args[1]==='statefulset') return JSON.stringify({metadata:metadata(args[2]),spec:{replicas:1}});
    if(args[1]==='applications.argoproj.io')return JSON.stringify({items:[{
      metadata:{...metadata('korenet-akskoreneet'),ownerReferences:owner?[{kind:'ApplicationSet',name:'korenet-umbrella-multicluster'}]:[]},
      spec:{source:{repoURL:'https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git',path:'Infrastructure/helm/korenet-umbrella',targetRevision:'a'.repeat(40)},destination:{server:'https://kubernetes.default.svc',namespace:'korenet'}},
      ...(active?{operation:{sync:{}}}:{})
    }]});
    if(args[1]==='applicationsets.argoproj.io')return JSON.stringify({items:[]});
    if(args[1]==='deployments,statefulsets,daemonsets')return JSON.stringify({items:[{
      kind:'Deployment',metadata:{name:'payments',namespace:'korenet',labels:{'app.kubernetes.io/instance':'korenet-akskoreneet'}},
      spec:{replicas:1,template:{spec:{containers:[{name:'payments',image:'example/payments:7.7.7'}]}}},status:{availableReplicas:0}
    }]});
    throw new Error('Unexpected query');
  };
}
test('promotion preserves explicit versions and reports incomplete ownership coverage',async()=>{
  const plan=await prepareFleetPromotion(correlationId,fixture(),async()=>'b'.repeat(40));
  assert.equal(plan.handoff.parameters.targetRevision,'b'.repeat(40));
  assert.deepEqual(plan.handoff.parameters.preExistingUnavailableDeployments,['payments']);
  assert.equal(plan.workloadsWithoutVerifiedOwner.length,1);
  assert.equal(plan.workloads[0].application,null);
  assert.equal(plan.fullFleetCoverageVerified,false);
  assert.equal(plan.workloads[0].images[0].image,'example/payments:7.7.7');
});
test('active sync or absent owner prevents executable promotion handoff',async()=>{
  const active=await prepareFleetPromotion(correlationId,fixture(true),async()=>'b'.repeat(40));
  assert.equal(active.handoff,null);
  assert.ok(active.blockers.some(message=>message.startsWith('Active sync')));
  const unowned=await prepareFleetPromotion(correlationId,fixture(false,false),async()=>'b'.repeat(40));
  assert.equal(unowned.handoff,null);
});
test('version discovery rejects HTTP errors and nonimmutable revisions',async()=>{
  await assert.rejects(resolveLatestMain(async()=>({ok:false,status:403})),/403/);
  await assert.rejects(resolveLatestMain(async()=>({ok:true,json:async()=>({sha:'latest'})})));
});
test('promotion timeout bounds match the executor release contract',async()=>{
  const plan=await prepareFleetPromotion(correlationId,fixture(),async()=>'b'.repeat(40));
  for(const timeoutSeconds of [300,600,1200,1800]){
    const parameters={...plan.handoff.parameters,timeoutSeconds};
    assert.deepEqual(promotionParametersSchema.parse(parameters),parameters);
  }
  for(const timeoutSeconds of [60,299,1801,300.5,'1200',null]){
    assert.equal(promotionParametersSchema.safeParse({...plan.handoff.parameters,timeoutSeconds}).success,false);
  }
});