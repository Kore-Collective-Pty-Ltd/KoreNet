const test = require('node:test');
const assert = require('node:assert/strict');
const express = require('express');
const { randomUUID } = require('node:crypto');
const { AsyncLocalStorage } = require('node:async_hooks');
const { Client } = require('@modelcontextprotocol/sdk/client/index.js');
const { StreamableHTTPClientTransport } = require('@modelcontextprotocol/sdk/client/streamableHttp.js');
const { createSecretlessOAuthRouter } = require('../dist/secretlessOAuth.js');
const { createSessionfulMcpHandler } = require('../dist/hubSessions.js');
const { createMcpServer } = require('../dist/index.js');

test('OAuth exchange to principal-bound HTTP hub exposes verified inbox discovery', {timeout:15000}, async t => {
  const previous = process.env.MCP_HUB_DYNAMIC_ENABLED;
  process.env.MCP_HUB_DYNAMIC_ENABLED = 'true';
  t.after(() => {
    if (previous === undefined) delete process.env.MCP_HUB_DYNAMIC_ENABLED;
    else process.env.MCP_HUB_DYNAMIC_ENABLED = previous;
  });
  // Only the external identity service and its bearer validation are fixtures.
  const token = randomUUID(), clientId = randomUUID(), oid = randomUUID();
  const redirect = 'https://chatgpt.com/connector/oauth/test-callback';
  const verifyAccessToken = async value => value === token ? {oid, scp:'KoreNet.Read'} : null;
  const identity = new AsyncLocalStorage();
  const handler = createSessionfulMcpHandler({createServer:createMcpServer, principal:()=>identity.getStore()});
  const app = express();
  app.use(createSecretlessOAuthRouter({
    tenantId:randomUUID(), clientId, publicBaseUrl:'https://mcp-sovereign.korenet.cloud', redirectUris:[redirect],
    verifyAccessToken, readAssertion:async()=>randomUUID(),
    fetchToken:async()=>({ok:true,status:200,text:async()=>JSON.stringify({access_token:token,token_type:'Bearer'})}),
  }));
  app.all('/mcp', express.json(), async (req,res,next) => {
    const claims = await verifyAccessToken(req.header('authorization')?.match(/^Bearer (.+)$/)?.[1]);
    if (!claims) return res.status(401).end();
    identity.run(claims.oid, () => handler(req,res).catch(next));
  });
  const server = app.listen(0,'127.0.0.1');
  await new Promise(resolve=>server.once('listening',resolve));
  const origin = 'http://127.0.0.1:' + server.address().port;
  const client = new Client({name:'gateway-contract',version:'1'});
  let transport;
  t.after(async()=>{
    try { if (transport?.sessionId) await transport.terminateSession(); }
    finally { await client.close(); server.closeAllConnections(); await new Promise(r=>server.close(r)); }
  });
  const denied = await fetch(origin+'/mcp',{method:'POST'});
  assert.equal(denied.status,401);
  const exchanged = await fetch(origin+'/oauth/token',{method:'POST',body:new URLSearchParams({
    grant_type:'authorization_code', client_id:clientId, redirect_uri:redirect, code:randomUUID(),
    code_verifier:'v'.repeat(43), scope:'api://'+clientId+'/KoreNet.Read',
  })});
  assert.equal(exchanged.status,200);
  const result = await exchanged.json();
  transport = new StreamableHTTPClientTransport(new URL(origin+'/mcp'),{
    requestInit:{headers:{authorization:'Bearer '+result.access_token}},
  });
  await client.connect(transport);
  assert.ok(transport.sessionId);
  const listed = (await client.listTools()).tools.map(tool=>tool.name);
  const call = async (name,args={})=>{
    const reply = await client.callTool({name,arguments:args});
    assert.ok(!reply.isError, `${name}: ${JSON.stringify(reply.content).slice(0, 1000)}`);
    return JSON.parse(reply.content[0].text);
  };
  const snapshot = await call('hub_active_tools');
  assert.equal(snapshot.authorizationChanged,false);
  for (const name of ['korenet_discover','korenet_mcp_tools','korenet_mcp_call',
    'nodedesk_sovereign_call','executor_requirements','executor_readiness']) {
    assert.ok(snapshot.pinned.includes(name) && listed.includes(name),name);
  }
  for (const name of ['hub_active_tools','hub_search_tools','hub_swap_tools','hub_discover_server'])
    assert.ok(snapshot.discoveryTools.includes(name) && listed.includes(name),name);
  const search = await call('hub_search_tools',{query:'agents_inbox'});
  assert.ok(search.tools.some(x=>x.name==='agents_inbox' && !x.active));
  assert.deepEqual(await call('hub_active_tools'),snapshot);
});
