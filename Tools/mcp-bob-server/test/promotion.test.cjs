const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const os=require('node:os');
const path=require('node:path');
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
test('version discovery requires a mounted credential and sanitizes access failures',async()=>{
  const previous=process.env.BOB_GITHUB_TOKEN_FILE;
  const directory=await fs.mkdtemp(path.join(os.tmpdir(),'bob-discovery-test-'));
  const tokenPath=path.join(directory,'credential');
  let calls=0;
  const unused=async()=>{calls++;throw new Error('Unexpected outbound request');};
  try {
    delete process.env.BOB_GITHUB_TOKEN_FILE;
    await assert.rejects(resolveLatestMain(unused),/BOB_GITHUB_TOKEN_FILE is required/);
    process.env.BOB_GITHUB_TOKEN_FILE=path.join(directory,'private-missing-path');
    await assert.rejects(resolveLatestMain(unused),error=>/unreadable/.test(error.message)&&!error.message.includes(directory));
    process.env.BOB_GITHUB_TOKEN_FILE=tokenPath;
    for(const content of ['', ' \n ', 'test-only\ninjected']) {
      await fs.writeFile(tokenPath,content);
      await assert.rejects(resolveLatestMain(unused),/empty or malformed/);
    }
    assert.equal(calls,0);
    await fs.writeFile(tokenPath,'test-only-not-a-real-credential\n');
    const authenticated=reply=>async(url,options)=>{
      assert.equal(url,'https://api.github.com/repos/Kore-Collective-Pty-Ltd/KoreNet/commits/main');
      assert.equal(options.headers.Authorization,'Bearer test-only-not-a-real-credential');
      assert.equal(options.redirect,'error');
      return reply;
    };
    for(const status of [401,403,404]) {
      await assert.rejects(resolveLatestMain(authenticated({ok:false,status})),error=>
        error.message.includes(`HTTP ${status}`)&&error.message.includes('verify repository access')
        &&!error.message.includes('test-only-not-a-real-credential'));
    }
    await assert.rejects(resolveLatestMain(authenticated({ok:true,json:async()=>({sha:'latest'})})));
    assert.equal(await resolveLatestMain(authenticated({ok:true,json:async()=>({sha:'b'.repeat(40)})})), 'b'.repeat(40));
  } finally {
    if(previous===undefined)delete process.env.BOB_GITHUB_TOKEN_FILE;
    else process.env.BOB_GITHUB_TOKEN_FILE=previous;
    await fs.rm(directory,{recursive:true,force:true});
  }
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