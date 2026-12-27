const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { CARD_REGISTRY_TOOLS, requireCardRegistryRead, projectCardRegistryResponse, readCardRegistry } = require('../dist/cardRegistryRead.js');

const result = rows => ({rows,rowCount:rows.length,truncated:false,correlationId:'11111111-2222-3333-4444-555555555555'});
const issuer = {issuer:'Example Issuer',network:'MasterCard',status:'REGISTERED',recordCount:'1'};
const processor = {issuer:'Other Issuer',processor:'Example Processor',network:'MasterCard',productTier:'WORLD_ELITE',status:'REGISTERED_WITH_NETWORK',recordCount:'1'};
const gate = {gateKind:'BIN_GO_LIVE',readinessStatus:'BLOCKED',productionStatus:'NOT_LIVE',approvalState:'NOT_REQUESTED',executionState:'NOT_EXECUTED'};
const valid = {authenticationMethod:'entra-oauth',verifiedClaims:{tid:'test-tenant',oid:'test-user',scp:'KoreNet.Read'}};

test('requires authenticated tenant-bound delegated read scope',()=>{
  requireCardRegistryRead(valid,'test-tenant');
  for(const caller of [undefined,{authenticationMethod:'shared-bearer'}, {...valid,verifiedClaims:{...valid.verifiedClaims,tid:'other'}},
    {...valid,verifiedClaims:{...valid.verifiedClaims,scp:'KoreNet.Write'}}, {...valid,verifiedClaims:{...valid.verifiedClaims,oid:''}}]) {
    assert.throws(()=>requireCardRegistryRead(caller,'test-tenant'), /DELEGATED_READ_REQUIRED/);
  }
  assert.throws(()=>requireCardRegistryRead(valid,undefined), /DELEGATED_READ_REQUIRED/);
});
test('only emits whitelisted programme metadata and rejects PAN-like values',()=>{
  const row = {...issuer,issuer:'Example 1234 5678 9012 3456',pan:'1234567890123456',cvv:'123',cardId:'private',credential_json:'private'};
  const projection=projectCardRegistryResponse('issuerRegistrations',result([row]));
  assert.deepEqual(projection.rows,[{issuer:null,network:'MasterCard',status:'REGISTERED',recordCount:'1'}]);
  assert.match(projection.responseDigest,/^[a-f0-9]{64}$/);
  assert.equal(projectCardRegistryResponse('binRouting',result([{binPrefix:'1234567890123456',status:'ACTIVE',recordCount:'1'}])).rows[0].binPrefix,null);
});
test('empty is distinct from invalid, failed, schema-changed or truncated response',()=>{
  assert.equal(projectCardRegistryResponse('issuerRegistrations',result([])).status,'EMPTY');
  for(const bad of [{rows:[]},{success:false,...result([])},result([{issuer:'missing fields'}]),{...result([]),rowCount:2}]) {
    assert.throws(()=>projectCardRegistryResponse('issuerRegistrations',bad));
  }
  assert.equal(projectCardRegistryResponse('issuerRegistrations',{...result([]),truncated:true}).status,'PARTIAL');
  const capped=projectCardRegistryResponse('issuerRegistrations',result(Array.from({length:101},()=>issuer)));
  assert.equal(capped.rows.length,100);
  assert.equal(capped.status,'PARTIAL');
});
test('fixed SQL reads reconcile competing issuer names without blessing registration or gate',async()=>{
  const calls=[];
  const report=await readCardRegistry('cards.issuers.list','test-correlation',async(sql,params,maxRows,id)=>{
    calls.push({sql,params,maxRows,id});
    if(sql.includes('FROM fabric.CardIssuerRegistrations i'))return result([issuer]);
    if(sql.includes('FROM fabric.IssuerProcessorRegistrations WHERE'))return result([processor]);
    if(sql.includes('teams.card_program_gate'))return result([gate]);
    return result([]);
  });
  assert.equal(calls.length,5);
  assert.equal(report.issuerComparison,'CONFLICTING_INTERNAL_ISSUER_NAMES');
  assert.equal(report.institutionalAuthority,'UNVERIFIED');
  assert.equal(report.releaseDecision,'NOT_ASSESSED');
  assert.equal(report.sections.find(s=>s.source==='programmeGate').rows[0].productionStatus,'NOT_LIVE');
  assert.ok(calls.every(c=>c.maxRows===101 && c.id==='test-correlation' && /^SELECT TOP \(101\)/.test(c.sql) && c.params.length===1));
});
test('every tool reports missing sources accurately and never leaks raw errors',async()=>{
  for(const name of Object.keys(CARD_REGISTRY_TOOLS)){
    const report=await readCardRegistry(name,'test',async()=>{throw Error('private credential');});
    assert.equal(report.observation,'PARTIAL_RECOVERY');
    assert.ok(report.sections.every(s=>s.status==='UNAVAILABLE'&&!s.rows));
    assert.ok(!JSON.stringify(report).includes('private credential'));
    assert.equal(report.externalEvidence.mastercardIca,'NOT_VERIFIED');
  }
  await assert.rejects(readCardRegistry('arbitrary.sql','test',async()=>result([])),/UNKNOWN_CARD_REGISTRY_TOOL/);
});
test('MCP registration, REST dispatch, REST catalogue and edge classification are all explicit',()=>{
  const gateway=fs.readFileSync(path.join(__dirname,'../src/index.ts'),'utf8');
  const policy=fs.readFileSync(path.join(__dirname,'../../../services/mcp-entra-edge/chatgpt-tool-policy.v1.yaml'),'utf8');
  for(const name of Object.keys(CARD_REGISTRY_TOOLS)){
    assert.ok(gateway.includes("'"+name+"',\n    CARD_REGISTRY_TOOLS"));
    assert.ok(gateway.includes("case '"+name+"':"));
    assert.ok(gateway.includes("'"+name+"': { desc:"));
    assert.ok(policy.includes(name+': READ_SENSITIVE'));
  }
  assert.match(gateway,/fleetMcpCall\('sql', 'sql_query'/);
  assert.match(gateway,/requireCardRegistryRead\(callerContext.getStore\(\)/);
});
