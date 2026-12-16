const test = require('node:test');
const assert = require('node:assert/strict');
const { omegaCatalogue, compareCatalogue, summarizeEndstate, mqsgaRequirements, summarizeSovereignProfile, omegaLiveCatalogue } = require('../dist/omegaRead.js');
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

test('Supreme and Eternal configuration modes map to the actual API source, not new catalogue IDs', () => {
  const source = fs.readFileSync(path.join(root,'KoreNet.API/Services/SovereignTierService.cs'),'utf8');
  const expected = [...source.matchAll(/\("([A-Z0-9_]+)",\s*"([a-z0-9-]+)"\)/g)].map(m=>({key:m[1],name:m[2]}));
  const profile = omegaCatalogue().sovereignProfiles;
  assert.equal(expected.length,6);
  assert.deepEqual(profile.modes.map(({key,name})=>({key,name})),expected);
  assert.ok(profile.modes.every(m=>m.deploymentState==='NOT_VERIFIED'));
  assert.equal(profile.canonicalEternalCapability,'OMEGA-A10');
  assert.equal(omegaCatalogue('OMEGA-A10').entries[0].name,'OmegaEternal');
  assert.equal(omegaCatalogue().total,77);
  assert.equal(profile.releaseDecision,'NOT_ASSESSED');
});
const profilePayload = () => ({module:'KoreNet.API',allTiersActive:false,
  modes:omegaCatalogue().sovereignProfiles.modes.map(({key,name})=>({key,name,enabled:name!=='supreme'})),
  canonicalProfile:{arbitrarySecret:'discard'}});
test('profile status rejects drift, false all-active and duplicate modes; projects only bools', () => {
  const p=profilePayload(), r=summarizeSovereignProfile(p);
  assert.equal(r.modes.find(m=>m.name==='supreme').reportedEnabled,false);
  assert.equal(r.allReportedEnabled,false);
  assert.equal(r.releaseDecision,'NOT_ASSESSED');
  assert.ok(!JSON.stringify(r).includes('arbitrarySecret'));
  assert.throws(()=>summarizeSovereignProfile({...p,allTiersActive:true}));
  assert.throws(()=>summarizeSovereignProfile({...p,modes:p.modes.slice(1)}));
  assert.throws(()=>summarizeSovereignProfile({...p,modes:p.modes.concat(p.modes[0])}));
  assert.throws(()=>summarizeSovereignProfile({...p,module:'wrong'}));
});
test('live catalogue independently observes fixed API profile without token forwarding or false promotion', async t => {
  const mock=t.mock.method(globalThis,'fetch',async (url,options)=>{
    assert.equal(options.method,'GET');
    assert.equal(options.redirect,'error');
    assert.equal(options.headers.Authorization,undefined);
    if(url==='https://omega-portal.korenet.cloud/omega/catalogue') return new Response(JSON.stringify(upstream),{headers:{'content-type':'application/json'}});
    assert.equal(url,'https://api.korenet.cloud/health/sovereign-tier');
    return new Response(JSON.stringify(profilePayload()),{headers:{'content-type':'application/json'}});
  });
  const r=await omegaLiveCatalogue('correlation');
  assert.equal(r.matches,true);
  assert.equal(r.sovereignProfile.status,'OBSERVED');
  assert.equal(r.sovereignProfile.releaseDecision,'NOT_ASSESSED');
  assert.equal(mock.mock.callCount(),2);
  mock.mock.mockImplementation(async url=>url.includes('omega-portal') ? new Response(JSON.stringify(upstream),{headers:{'content-type':'application/json'}}) : new Response('unavailable',{status:503}));
  const partial=await omegaLiveCatalogue('correlation');
  assert.equal(partial.matches,true);
  assert.equal(partial.sovereignProfile.status,'UNAVAILABLE');
});
