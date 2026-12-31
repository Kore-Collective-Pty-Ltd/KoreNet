const { test } = require('node:test');
const assert = require('node:assert/strict');
const { randomUUID } = require('node:crypto');
const { McpServer } = require('@modelcontextprotocol/sdk/server/mcp.js');
const { Client } = require('@modelcontextprotocol/sdk/client/index.js');
const { InMemoryTransport } = require('@modelcontextprotocol/sdk/inMemory.js');
const { gpuInventory, gpuOperator, maintenance } = require('../dist/gpuAdministration');
const { authorized, registerAdministration, adminCaller, classification, pipelineDeployments, routes } = require('../dist/administration');
const { parseReport, reports } = require('../dist/adminData');
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const correlationId = randomUUID();
const uid = randomUUID();
const identity = { tid: tenantId, oid: randomUUID(), exp: Math.floor(Date.now()/1000)+120,
  roles: ['KoreNet.Bob.Gpu.Read'] };
const gpu = { metadata: { name:'gpu-1', uid, resourceVersion:'42', labels:{ 'nvidia.com/gpu.product':'A100', private:'hidden' } },
  spec:{}, status:{ conditions:[{type:'Ready',status:'True'}],
    capacity:{cpu:'8','nvidia.com/gpu.shared':'8'}, allocatable:{'nvidia.com/mig-1g.5gb':'3'} } };
const list = items => async args => {
  assert.equal(args[0], 'get');
  return JSON.stringify({items});
};

test('restricts access to current verified tenant, lifetime, operation and domain', () => {
  assert.equal(authorized(identity,tenantId,'Gpu',false),true);
  assert.equal(authorized(identity,tenantId,'Gpu',true),false);
  assert.equal(authorized(identity,tenantId,'Corridor',false),false);
  assert.equal(authorized({...identity,scp:'KoreNet.Read'},tenantId,'Gpu',false),false);
  assert.equal(authorized({...identity,scp:'KoreNet.Bob.Corridor.Prepare'},tenantId,'Corridor',true),true);
  for(const c of [undefined,{}, {...identity,exp:0},{...identity,tid:randomUUID()}])
    assert.equal(authorized(c,tenantId,'Gpu',false),false);
});

test('SDK lists strict tools, rejects unauthenticated requests, extra fields and wrong tenant', async () => {
  const server = new McpServer({name:'test',version:'1'});
  registerAdministration(server,tenantId,()=>{});
  const client = new Client({name:'test',version:'1'});
  const [a,b] = InMemoryTransport.createLinkedPair();
  await Promise.all([server.connect(a),client.connect(b)]);
  try {
    const tools=(await client.listTools()).tools;
    assert.equal(tools.length,16);
    for (const name of ['bob_validateGatewayOAuth','bob_validateMcpHub']) {
      assert.ok(tools.some(t=>t.name===name));
      const denied=await client.callTool({name,arguments:{tenantId,correlationId}});
      assert.equal(JSON.parse(denied.content[0].text).status,'DENIED');
    }
    assert.ok(tools.every(t=>t.annotations.readOnlyHint && t.inputSchema.additionalProperties===false));
    const call=(extra)=>client.callTool({name:'bob_getNostroVostroCoverage',arguments:{tenantId,correlationId,...extra}});
    assert.equal(JSON.parse((await call({})).content[0].text).status,'DENIED');
    for (const extra of [{sql:'SELECT 1'},{tenantId:randomUUID()},{currency:'usd'},{execute:true}])
      assert.equal((await call(extra)).isError,true);
  } finally { await client.close(); await server.close(); }
});

test('returns only NVIDIA resources, keeps shared and MIG units separate', async () => {
  const cpu={...gpu,metadata:{...gpu.metadata,labels:{}},status:{capacity:{cpu:'4'}}};
  const inventory=await gpuInventory(list([gpu,cpu]));
  assert.equal(inventory.nodes.length,1);
  assert.deepEqual(inventory.nodes[0].capacity,{'nvidia.com/gpu.shared':'8'});
  assert.deepEqual(inventory.nodes[0].allocatable,{'nvidia.com/mig-1g.5gb':'3'});
  assert.ok(!JSON.stringify(inventory).includes('hidden'));
});

test('node change uses live UID and resource version and never applies',async()=>{
  const p=await maintenance('gpu-1',uid,true,list([gpu]));
  assert.deepEqual(p.patch.map(t=>t.value),[uid,'42',true]);
  assert.equal(p.executorBound,false);
  await assert.rejects(maintenance('gpu-1',randomUUID(),true,list([gpu])));
  await assert.rejects(maintenance('gpu-1',uid,false,list([{...gpu,spec:{unschedulable:true},status:{...gpu.status,conditions:[]}}])));
});

test('daemonset with stale generation is not converged',async()=>{
  const ds={metadata:{name:'nvidia-device-plugin',namespace:'system',generation:5},
    status:{observedGeneration:4,numberReady:2,updatedNumberScheduled:2,desiredNumberScheduled:2}};
  assert.equal((await gpuOperator(list([ds]))).controllers[0].converged,false);
});

test('deployment checks use two fixed targets and distinguish missing deployments',async()=>{
  const result=await pipelineDeployments(async ([verb,kind,name])=>{
    assert.deepEqual([verb,kind],['get','deployment.apps']);
    if(name==='koresettle') return '';
    return JSON.stringify({metadata:{name,namespace:'default',generation:3},
      spec:{replicas:1,template:{spec:{containers:[{name:'app',image:'test',env:['private']}]}}},
      status:{observedGeneration:3,availableReplicas:1,updatedReplicas:1,replicas:1}});
  });
  assert.deepEqual(result.deployments.map(d=>d.status),['CONVERGED','NOT_FOUND']);
  assert.ok(!JSON.stringify(result).includes('private'));
});

test('fixed reports reject errors, mismatches, incomplete results and strip extra fields',()=>{
  const data={rows:[{eligible:12,accountNumber:'hidden'}],correlationId,truncated:false,rowCount:1};
  const parse=extra=>parseReport('classify',correlationId,{content:[{type:'text',text:JSON.stringify({...data,...extra})}]});
  assert.deepEqual(parse({}),[{eligible:12}]);
  for(const extra of [{rowCount:2},{truncated:true},{correlationId:randomUUID()},{rows:[{error:true}]}])
    assert.throws(()=>parse(extra));
  for(const sql of Object.values(reports)) {
    assert.match(sql,/^SELECT /);
    assert.doesNotMatch(sql,/\b(INSERT|UPDATE|DELETE|MERGE|EXEC|DROP|account_number|balance|IBAN)\b/i);
  }
});

test('nostro proposal refuses scope drift and always prepares execute=false',async()=>{
  const read=async()=>[{eligible:3}];
  await assert.rejects(classification(correlationId,4,read));
  const p=await classification(correlationId,3,read);
  assert.equal(p.parameters.expectedRowCount,3);
  assert.equal(p.parameters.execute,false);
  assert.equal(p.signed,false);
});

test('CRM-only evidence is never promoted to operational routing',async()=>{
  const view=await routes(correlationId,'X',async key=> key==='links'?[{code:'X'}]:[]);
  assert.equal(view.fabricEvidence,'NO_MATCH');
  assert.equal(view.crm.length,1);
});

test('request identity cannot be supplied by a caller in the payload',async()=>{
  const handlers={};
  registerAdministration({registerTool:(name,config,handler)=>handlers[name]=handler},tenantId,()=>{});
  const check=handlers.bob_getNvidiaGpuInventory;
  await assert.rejects(check({tenantId,correlationId,roles:identity.roles}));
  const result=await adminCaller.run({...identity,roles:['KoreNet.Bob.Pipeline.Read']},()=>check({tenantId,correlationId}));
  assert.equal(result.isError,true);
  assert.equal(adminCaller.getStore(),undefined);
});

test('build proposal pins main without performing any build or deployment', async t=>{
  const fs = require('node:fs/promises');
  const os = require('node:os');
  const path = require('node:path');
  const root = await fs.mkdtemp(path.join(os.tmpdir(),'bob-test-'));
  const previous = process.env.BOB_GITHUB_TOKEN_FILE;
  const token = path.join(root,'test');
  await fs.writeFile(token,'test-only',{mode:0o600});
  process.env.BOB_GITHUB_TOKEN_FILE=token;
  t.after(async()=>{
    if(previous===undefined)delete process.env.BOB_GITHUB_TOKEN_FILE;
    else process.env.BOB_GITHUB_TOKEN_FILE=previous;
    await fs.rm(root,{recursive:true,force:true});
  });
  const sha='a'.repeat(40);
  const mock=t.mock.method(global,'fetch',async (url,options)=>{
    assert.equal(url,'https://api.github.com/repos/Kore-Collective-Pty-Ltd/KoreNet/commits/main');
    assert.equal(options.redirect,'error');
    return Response.json({sha});
  });
  const handlers={};
  registerAdministration({registerTool:(name,config,handler)=>handlers[name]=handler},tenantId,()=>{});
  const result=await adminCaller.run({...identity,roles:['KoreNet.Bob.Pipeline.Prepare']},
    ()=>handlers.bob_preparePipelineBuild({tenantId,correlationId}));
  assert.equal(mock.mock.callCount(),1);
  const body=JSON.parse(result.content[0].text);
  assert.equal(body.executed,false);
  assert.equal(body.parameters.execute,false);
  assert.equal(body.parameters.sourceSha,sha);
  assert.equal(body.signed,false);
  assert.ok(!result.content[0].text.includes('test-only'));
});
