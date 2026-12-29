const test = require('node:test');
const assert = require('node:assert/strict');
const { omegaCatalogue, compareCatalogue, summarizeEndstate, mqsgaRequirements, summarizeSovereignProfile, omegaLiveCatalogue, omegaLights } = require('../dist/omegaRead.js');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '../../..');
const catalogue = omegaCatalogue().entries;
const upstream = catalogue.map(e => ({ catalogueId:e.id,name:e.name,tier:e.tier,implementedBy:e.id }));
test('all 94 distinct IDs match canonical C# source', () => {
  const cs = fs.readFileSync(path.join(root,'KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs'),'utf8');
  const expected = [...cs.matchAll(/\bE\(\s*"([^"]+)",\s*"([^"]+)",\s*OmegaTier\.(\w+)/g)].map(m=>({id:m[1],name:m[2],tier:m[3]}));
  assert.equal(expected.length,94);
  assert.equal(new Set(expected.map(e=>e.id)).size,94);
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
  assert.equal(result.missing.length,93);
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
  assert.equal(omegaCatalogue().total,94);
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

test('OMEGA94 requirements are canonical; Supreme plan uses validated OmegaOmega findings', () => {
  const campaign=omegaCatalogue().omega94Campaign;
  assert.equal(campaign.target,94);
  assert.equal(campaign.canonical,94);
  assert.ok(campaign.additions.every(x=>catalogue.filter(e=>e.name===x.name).length===1));
  assert.ok(campaign.additions.every(x=>x.implementedBy===x.id));
  const forged = upstream.map(x=>x.catalogueId==='OMEGA-A31'?{...x,implementedBy:null}:x);
  assert.deepEqual(compareCatalogue(forged).drift,['OMEGA-A31']);
  assert.equal(campaign.classification,'CANONICAL_SOURCE_SERVICES_RUNTIME_UNVERIFIED');
  assert.deepEqual(campaign.additions.map(x=>x.name),['OmegaSupreme','OmegaCredit','OmegaCollateral','OmegaExposure']);
  assert.equal(omegaCatalogue().entries.some(e=>e.name==='OmegaSupreme'),true);
  const row=(id,state,findings={})=>({...upstream.find(e=>e.catalogueId===id),state,verification:'Verified',
    unmetCriteria:[],externalBlockers:[],complianceFindings:[],failureFindings:[],...findings});
  const r=summarizeEndstate({entries:[
    row('OMEGA-04','Operational'),row('OMEGA-A16','Failed',{failureFindings:['failure']}),
    row('OMEGA-A17','Operational'),row('OMEGA-A10','Operational',{unmetCriteria:['recovery_verified']}),
    row('OMEGASETTLEMENT','ExternalDependencyBlocked',{externalBlockers:['institution']})
  ],totalCount:5,certifiedCount:0,converged:false});
  const plan=r.supremePlan, items=plan.workItems;
  const source=fs.readFileSync(path.join(root,'KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs'),'utf8');
  const deps=source.match(/E\("OMEGA-A17",[\s\S]*?dependencies:\s*\[([^\]]+)\]/)[1].match(/"([^"]+)"/g).map(x=>JSON.parse(x));
  const infinity=items.find(x=>x.id==='OMEGA-A17');
  assert.deepEqual(infinity.dependencies.map(x=>x.id),deps);
  assert.ok(infinity.dependencies.every(x=>x.unresolved));
  assert.equal(infinity.action,'RECONCILE_DECLARED_PREREQUISITES');
  assert.equal(items.find(x=>x.id==='OMEGA-A16').action,'TRIAGE_FAILURE');
  assert.equal(items.find(x=>x.id==='OMEGA-A10').action,'REMEDIATE_UNMET_ACCEPTANCE_AND_EVIDENCE');
  assert.equal(items.find(x=>x.id==='OMEGASETTLEMENT').action,'RESOLVE_EXTERNAL_DEPENDENCY_WITH_OWNER');
  assert.equal(items.find(x=>x.id==='OMEGA-01').action,'DISCOVER_MISSING_DEPLOYMENT_AND_EVIDENCE');
  assert.equal(items.length,94);
  assert.equal(items.find(x=>x.id==='OMEGA-A31').action,'DISCOVER_MISSING_DEPLOYMENT_AND_EVIDENCE');
  assert.equal(campaign.releaseDecision,'NOT_ASSESSED');
  assert.equal(plan.dependencyDiscoveryComplete,false);
  assert.equal(plan.releaseDecision,'NOT_ASSESSED');
});

const { WorkloadIdentityCredential } = require('@azure/identity');
const testAudience = 'api://11111111-1111-1111-1111-111111111111';
function configureOmegaIdentity(t, audience = testAudience) {
  const values = {
    KORENET_OMEGA_PORTAL_READ_ENABLED: 'true',
    KORENET_OMEGA_PORTAL_READ_ENTRA_AUDIENCE: audience,
    AZURE_TENANT_ID: '22222222-2222-2222-2222-222222222222',
    AZURE_CLIENT_ID: '33333333-3333-3333-3333-333333333333',
    AZURE_FEDERATED_TOKEN_FILE: '/nonexistent/omega-test-token'
  };
  const original = Object.fromEntries(Object.keys(values).map(k => [k, process.env[k]]));
  t.after(() => {
    for (const [key, value] of Object.entries(original)) {
      if (value === undefined) delete process.env[key]; else process.env[key] = value;
    }
  });
  Object.assign(process.env, values);
}
test('opt-in workload identity is audience-bound and never forwarded to the separate API origin', async t => {
  configureOmegaIdentity(t);
  const token = t.mock.method(WorkloadIdentityCredential.prototype, 'getToken', async scope => {
    assert.equal(scope, testAudience + '/.default');
    return { token: 'synthetic-test-token', expiresOnTimestamp: Date.now() + 60000 };
  });
  const fetchMock = t.mock.method(globalThis, 'fetch', async (url, options) => {
    assert.equal(options.redirect, 'error');
    assert.equal(options.method, 'GET');
    if (url === 'https://omega-portal.korenet.cloud/omega/catalogue') {
      assert.equal(options.headers.Authorization, 'Bearer synthetic-test-token');
      return new Response(JSON.stringify(upstream), { headers: {'content-type':'application/json'} });
    }
    assert.equal(url, 'https://api.korenet.cloud/health/sovereign-tier');
    assert.equal(options.headers.Authorization, undefined);
    return new Response(JSON.stringify(profilePayload()), { headers: {'content-type':'application/json'} });
  });
  assert.equal((await omegaLiveCatalogue('correlation')).matches, true);
  assert.equal(token.mock.callCount(), 1);
  assert.equal(fetchMock.mock.callCount(), 2);
});
test('invalid audience fails closed without outbound request', async t => {
  configureOmegaIdentity(t, 'https://unverified.invalid');
  const fetchMock = t.mock.method(globalThis, 'fetch', async () => { throw new Error('unexpected fetch'); });
  await assert.rejects(omegaLights('correlation'), /verified Entra application audience binding/);
  assert.equal(fetchMock.mock.callCount(), 0);
});
test('identity acquisition errors are sanitized and do not fall back anonymously', async t => {
  configureOmegaIdentity(t);
  t.mock.method(WorkloadIdentityCredential.prototype, 'getToken', async () => { throw new Error('provider diagnostic'); });
  const fetchMock = t.mock.method(globalThis, 'fetch', async () => { throw new Error('unexpected fetch'); });
  await assert.rejects(omegaLights('correlation'), { message: 'Omega portal workload identity token acquisition failed' });
  assert.equal(fetchMock.mock.callCount(), 0);
});
test('authenticated 401 is not retried anonymously', async t => {
  configureOmegaIdentity(t);
  t.mock.method(WorkloadIdentityCredential.prototype, 'getToken', async () => ({ token: 'synthetic-test-token', expiresOnTimestamp: Date.now() + 60000 }));
  const fetchMock = t.mock.method(globalThis, 'fetch', async (url, options) => {
    assert.equal(url, 'https://omega-portal.korenet.cloud/omega/lights');
    assert.equal(options.headers.Authorization, 'Bearer synthetic-test-token');
    return new Response('unauthorized', {status:401});
  });
  await assert.rejects(omegaLights('correlation'), /Omega portal HTTP 401/);
  assert.equal(fetchMock.mock.callCount(), 1);
});
