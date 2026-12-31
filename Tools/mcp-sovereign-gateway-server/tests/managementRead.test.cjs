const test=require('node:test');
const assert=require('node:assert/strict');
const {managementProjection,extractMcpRead,namedManagementRead,managementDashboard,gatewayBridgeInventory}=require('../dist/managementRead.js');
test('projection discards accounts, balances, tokens and raw transaction records',()=>{
  const r=managementProjection({status:200,overview:{vaultCount:3,balance:900000,account:'private',items:[{secret:'x'}]},statusBreakdown:{pendingCount:2},token:'x'});
  assert.deepEqual(r,{overview:{vaultCount:3},statusBreakdown:{pendingCount:2}});
  assert.throws(()=>managementProjection({success:false}));
  assert.throws(()=>managementProjection({status:401}));
});
test('MCP error cannot become success',()=>{
  assert.throws(()=>extractMcpRead({jsonrpc:'2.0',error:{code:-1}}));
  assert.throws(()=>extractMcpRead({jsonrpc:'2.0',result:{isError:true}}));
});
test('only exact named reads accepted and caller arguments cannot override downstream',async()=>{
  let called;
  const r=await namedManagementRead('payments.metrics','correlation',async (server,tool,args,id)=>{
    called={server,tool,args,id};return {jsonrpc:'2.0',result:{content:[{type:'text',text:'{"pendingCount":4,"account":"secret"}'}]}};
  });
  assert.equal(called.tool,'payments_getPaymentMetrics');
  assert.deepEqual(called.args,{includePortfolio:false,correlationId:'correlation'});
  assert.deepEqual(r.metrics,{pendingCount:4});
  await assert.rejects(namedManagementRead('__proto__','correlation',async()=>{throw Error('must not execute')}));
});
test('dashboard preserves failed source and never certifies',async()=>{
  let active=0,max=0;
  const r=await managementDashboard('correlation',async name=>{
    active++;max=Math.max(max,active);await Promise.resolve();active--;
    if(name==='crypto.health')throw Error('unavailable');
    return {status:'observed'};
  });
  assert.ok(max<=4);
  assert.equal(r.sections.find(x=>x.name==='crypto.health').status,'UNAVAILABLE');
  assert.equal(r.releaseDecision,'NOT_ASSESSED');
});
test('gateway inventory preserves Vale and repository component classifications',()=>{
  const r=gatewayBridgeInventory();
  assert.equal(r.components.length,18);
  assert.ok(r.supplementalContracts.some(x=>x.name==='Vale'&&x.state==='RESOURCE_AUTHORIZATION_REQUIRED'));
  assert.equal(r.classification,'REPOSITORY_DECLARATIONS');
});

test('gateway convergence reports missing and unexpected keys without certification',()=>{
  const {compareGatewayCatalogue,operationEvidenceChecklist}=require('../dist/managementRead.js');
  const r=compareGatewayCatalogue({mcpServers:[{server:'unknown-test'}]},{controlPlanes:[]});
  assert.ok(r.missing.length>0);assert.deepEqual(r.unexpected,['unknown-test']);
  for(const d of ['cases','incidents','cards','vale','settlement','inbound']){
    const v=operationEvidenceChecklist(d);assert.equal(v.verified,false);assert.ok(v.required.length>0);
  }
  assert.throws(()=>operationEvidenceChecklist('__proto__'));
});

test('finality overview does not promote healthy layers or missing sources to settled',async()=>{
  const {finalityRequirements,finalityOverview}=require('../dist/finalityRead.js');
  assert.ok(finalityRequirements().dlt.finality.includes('NETWORK_FINALITY_SATISFIED'));
  assert.ok(finalityRequirements().dlt.bridge.includes('DESTINATION_FINALITY'));
  const report=await finalityOverview('correlation',async n=>{if(n==='ledger.truth')throw Error('missing');return {status:'healthy'};});
  assert.equal(report.sections.find(x=>x.name==='ledger.truth').status,'UNAVAILABLE');
  assert.equal(report.transactionFinality,'NOT_ASSESSED');
});


test('vault reads expose only fixed reported HTTP auth classification', async()=>{
  const envelope=(failure)=>({jsonrpc:'2.0',result:{isError:true,content:[{type:'text',text:JSON.stringify(failure)}]}});
  const fault=(operation,message)=>({success:false,status:'ERROR',operation,message,context:{token:'never-return-this'}});
  const statusOp='korevaults_getStatus';
  const overviewOp='korevaults_getOverview';
  await assert.rejects(namedManagementRead('vaults.status','correlation',async()=>envelope(fault(statusOp,'KoreNet API GET /api/v1/vault/operations -> HTTP 401'))), {message:'Downstream vault API authentication rejected (reported HTTP 401)'});
  await assert.rejects(namedManagementRead('vaults.overview','correlation',async()=>envelope(fault(overviewOp,'KoreNet API response HTTP 403'))), {message:'Downstream vault API authorization denied (reported HTTP 403)'});
  for(const value of [
    fault(overviewOp,'KoreNet API response HTTP 401'),
    fault(statusOp,'KoreNet API GET /wrong/path -> HTTP 401'),
    fault(statusOp,'KoreNet API response HTTP 401 secret=never-return-this'),
    {...fault(statusOp,'KoreNet API response HTTP 401'),success:true}
  ]) assert.throws(()=>extractMcpRead(envelope(value),statusOp), {message:'Downstream MCP tool error'});
  assert.throws(()=>extractMcpRead(envelope(fault(statusOp,'KoreNet API response HTTP 401'))), {message:'Downstream MCP tool error'});
  assert.throws(()=>extractMcpRead({jsonrpc:'2.0',result:{isError:true,content:[{type:'text',text:'{malformed'}]}},statusOp), {message:'Downstream MCP tool error'});
  assert.throws(()=>extractMcpRead({jsonrpc:'2.0',result:{isError:true,content:[{type:'text',text:'x'.repeat(8193)}]}},statusOp), {message:'Downstream MCP tool error'});
  assert.throws(()=>extractMcpRead({jsonrpc:'2.0',result:{isError:true,content:[{type:'text',text:'{}'},{type:'text',text:'{}'}]}},statusOp), {message:'Downstream MCP tool error'});
});
