const test = require('node:test');
const assert = require('node:assert/strict');
const { omegaCatalogue, compareCatalogue, summarizeEndstate, mqsgaRequirements } = require('../dist/omegaRead.js');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '../../..');
const catalogue = omegaCatalogue().entries;
const upstream = catalogue.map(e => ({ catalogueId:e.id,name:e.name,tier:e.tier,implementedBy:e.id }));
test('all 77 distinct IDs match canonical C# source', () => {
  const cs = fs.readFileSync(path.join(root,'KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs'),'utf8');
  const expected = [...cs.matchAll(/\bE\(\s*"([^"]+)",\s*"([^"]+)",\s*OmegaTier\.(\w+)/g)].map(m=>({id:m[1],name:m[2],tier:m[3]}));
  assert.equal(expected.length,77);
  assert.equal(new Set(expected.map(e=>e.id)).size,77);
  assert.deepEqual(catalogue,expected);
  assert.equal(omegaCatalogue('OMEGA-A17').entries[0].name,'OmegaInfinityPrime');
  assert.throws(()=>omegaCatalogue('../unsafe'));
});
test('live catalogue detects missing, duplicate, unknown and drift', () => {
  assert.equal(compareCatalogue(upstream).matches,true);
  const modified = upstream.slice(1).concat(upstream[1],{catalogueId:'OMEGA-UNKNOWN',name:'unknown',tier:20,implementedBy:'OMEGA-UNKNOWN'});
  modified[2] = {...modified[2],name:'wrong'};
  const r=compareCatalogue(modified);
  assert.equal(r.matches,false);
  assert.equal(r.missing[0],upstream[0].catalogueId);
  assert.equal(r.duplicates.length,1);
  assert.equal(r.unknown.length,1);
  assert.equal(r.drift.length,1);
});
test('MQSGA enumerates all canonical gates without claiming current release results', () => {
  const source=JSON.parse(fs.readFileSync(path.join(root,'config/certification/omega-certification-evidence.v1.json'),'utf8'));
  const r=mqsgaRequirements();
  assert.deepEqual(r.gates.map(g=>g.id),Object.keys(source.checks));
  assert.equal(r.total,16);
  assert.equal(r.releaseDecision,'NOT_ASSESSED');
  assert.ok(r.gates.every(g=>g.status==='NOT_VERIFIED_FOR_CURRENT_RELEASE'));
});
test('endstate records incomplete observations and rejects invented convergence', () => {
  const row = {...upstream[0],state:'Operational',verification:'Verified',unmetCriteria:['recovery_verified'],externalBlockers:[],complianceFindings:[],failureFindings:[]};
  const result=summarizeEndstate({entries:[row],totalCount:1,certifiedCount:0,converged:false});
  assert.equal(result.missing.length,76);
  assert.equal(result.reportedCertified,0);
  assert.equal(result.releaseDecision,'NOT_ASSESSED');
  assert.throws(()=>summarizeEndstate({entries:[row],totalCount:1,certifiedCount:0,converged:true}));
  assert.throws(()=>summarizeEndstate({entries:[row,row],totalCount:2,certifiedCount:0,converged:false}));
});
