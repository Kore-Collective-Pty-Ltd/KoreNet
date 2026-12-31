const test = require('node:test');
const assert = require('node:assert/strict');
const { randomUUID } = require('node:crypto');
const { mkdtemp, writeFile, rm } = require('node:fs/promises');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const { gatewayOAuth, gatewayHub, inspectHub } = require('../dist/gatewayValidation');
const { authorized } = require('../dist/administration');
const id = randomUUID();
const base = 'https://mcp-sovereign.korenet.cloud';
const root = base + '/.well-known/oauth-protected-resource';
const scopes = ['Read','Write'].map(s=>'api://b145aae8-d696-45db-b2f3-edb06cf75c32/KoreNet.'+s);
function metadata(overrides={},status=401,challenge=root) {
  return async (url,options)=>{
    assert.equal(options.redirect,'error');
    assert.equal(new Headers(options.headers).has('authorization'),false);
    if(url===base+'/mcp') {
      assert.equal(JSON.parse(options.body).method,'tools/list');
      return new Response(null,{status,headers:{'WWW-Authenticate':'Bearer realm="'+base+'", resource_metadata="'+challenge+'", scope="read"'}});
    }
    if ([root,root+'/mcp'].includes(url)) return Response.json({resource:base,
      authorization_servers:[base],bearer_methods_supported:['header'],scopes_supported:scopes,...overrides.resource});
    assert.equal(url,base+'/.well-known/oauth-authorization-server');
    return Response.json({issuer:base,authorization_endpoint:base+'/oauth/authorize',token_endpoint:base+'/oauth/token',
      code_challenge_methods_supported:['S256'],token_endpoint_auth_methods_supported:['none'],scopes_supported:scopes,
      response_types_supported:['code'],grant_types_supported:['authorization_code','refresh_token'],...overrides.issuer});
  };
}

test('uses Gateway grants only and reports metadata separately from interactive OAuth',async()=>{
  const user = {tid:id,oid:randomUUID(),exp:Math.floor(Date.now()/1000)+60,scp:'KoreNet.Bob.Gateway.Read'};
  assert.equal(authorized(user,id,'Gateway',false),true);
  assert.equal(authorized({...user,scp:'KoreNet.Bob.Pipeline.Read'},id,'Gateway',false),false);
  const info = await gatewayOAuth(metadata());
  assert.equal(info.status,'VALIDATED');
  assert.equal(info.interactiveLoginVerified,false);
  assert.equal(info.tokenRenewalVerified,false);
});

test('rejects issuer substitution, PKCE downgrade, missing scopes and invalid challenges',async()=>{
  for (const request of [metadata({issuer:{issuer:'https://invalid.example'}}),
    metadata({issuer:{code_challenge_methods_supported:['plain','S256']}}),
    metadata({resource:{scopes_supported:[]}}),metadata({},200),metadata({},401,root+'.invalid')])
    assert.equal((await gatewayOAuth(request)).status,'MISMATCH');
});

const pinned = ['korenet_discover','korenet_mcp_tools','korenet_mcp_call','nodedesk_sovereign_call','executor_requirements','executor_readiness'];
const controls = ['hub_active_tools','hub_search_tools','hub_swap_tools','hub_discover_server'];
const listed = [...pinned,...controls].map(name=>({name,inputSchema:{type:'object'}}));
function hubData() {
  return {
    hub_active_tools:{revision:3,authorizationChanged:false,pinned,active:pinned,discoveryTools:controls},
    hub_search_tools:{revision:3,tools:[{name:'agents_inbox'}]},
    korenet_discover:{provenance:{correlationId:id,authenticationMethod:'entra-oauth',fabricated:false,
      timestampUtc:new Date().toISOString(),policyDecision:'ALLOW_READ'},result:{mcpServers:[{server:'bob'}]}},
  };
}
const reply = value=>({content:[{type:'text',text:JSON.stringify(value)}]});
const fixture = data=>({
  listTools:async({cursor})=>cursor?{tools:listed.slice(2)}:{tools:listed.slice(0,2),nextCursor:'next'},
  callTool:async({name})=>reply(data[name]),
});

test('absent credentials or palette do not pass, repeated cursors fail closed',async()=>{
  assert.equal((await gatewayHub(id,'')).status,'NOT_CONFIGURED');
  assert.equal((await inspectHub({listTools:async()=>({tools:[]})},id)).status,'INCOMPLETE_PALETTE');
  await assert.rejects(inspectHub({listTools:async()=>({tools:[],nextCursor:'same'})},id));
});

test('missing Bob and inbox remain separate from session verification',async()=>{
  const d = hubData();
  d.korenet_discover.result.mcpServers=[{server:'sql'}];
  d.hub_search_tools.tools=[];
  const status = await inspectHub(fixture(d),id);
  assert.equal(status.status,'PARTIAL');
  assert.equal(status.sessionVerified,true);
  assert.equal(status.inboxListed,false);
  assert.equal(status.bobListed,false);
  assert.equal(status.acknowledgementVerified,false);
});

test('rejects stale, uncorrelated, fallback or inconsistent hub replies',async()=>{
  for(const patch of [{correlationId:randomUUID()},{timestampUtc:new Date(0).toISOString()},
    {authenticationMethod:'shared-bearer'},{fabricated:true},{policyDecision:'DENY'}]) {
    const d=hubData();
    Object.assign(d.korenet_discover.provenance,patch);
    await assert.rejects(inspectHub(fixture(d),id));
  }
  const d=hubData();
  d.hub_search_tools.revision++;
  await assert.rejects(inspectHub(fixture(d),id));
  await assert.rejects(inspectHub({...fixture(d),callTool:async()=>({...reply(d.hub_active_tools),isError:true})},id));
});

test('real MCP client limits credentials and requests to gateway reads and closes the session',async t=>{
  const directory = await mkdtemp(join(tmpdir(),'gw-validation-'));
  t.after(()=>rm(directory,{force:true,recursive:true}));
  const file = join(directory,'access');
  const credential = randomUUID();
  await writeFile(file,credential,{mode:0o600});
  const calls=[],data=hubData();
  let terminated=false;
  t.mock.method(global,'fetch',async(url,init)=>{
    assert.equal(String(url),base+'/mcp');
    assert.equal(init.redirect,'error');
    assert.equal(init.headers.get('authorization'),'Bearer '+credential);
    if(init.method==='GET') return new Response(null,{status:405});
    if(init.method==='DELETE') { terminated=true; return new Response(null,{status:204}); }
    const rpc=JSON.parse(init.body);
    if(rpc.method==='notifications/initialized') return new Response(null,{status:202});
    let result;
    if(rpc.method==='initialize') result={protocolVersion:rpc.params.protocolVersion,capabilities:{tools:{}},serverInfo:{name:'hub',version:'1'}};
    else if(rpc.method==='tools/list') result={tools:listed};
    else {
      assert.equal(rpc.method,'tools/call');
      calls.push(rpc.params.name);
      if(rpc.params.name==='korenet_discover') assert.equal(rpc.params.arguments.correlationId,id);
      result=reply(data[rpc.params.name]);
    }
    return Response.json({jsonrpc:'2.0',id:rpc.id,result},{headers:{'mcp-session-id':'isolated'}});
  });
  const r=await gatewayHub(id,file);
  assert.equal(r.status,'VALIDATED');
  assert.ok(!JSON.stringify(r).includes(credential));
  assert.equal(terminated,true);
  assert.deepEqual(calls,['hub_active_tools','hub_search_tools','korenet_discover']);
});
