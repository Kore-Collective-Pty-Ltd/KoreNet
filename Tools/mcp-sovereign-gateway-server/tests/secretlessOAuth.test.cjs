const { test } = require('node:test');
const assert = require('node:assert/strict');
const express = require('express');
const { createHash } = require('node:crypto');
const { mkdtemp, writeFile, rm } = require('node:fs/promises');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const { createSecretlessOAuthRouter, parseRedirectUris } = require('../dist/secretlessOAuth.js');
const clientId = 'b145aae8-d696-45db-b2f3-edb06cf75c32';
const redirect = 'https://chatgpt.com/connector/oauth/test-callback';
const verifier = 'v'.repeat(43);

async function fixture(t, overrides = {}) {
  const calls = [], failures = [];
  const app = express();
  app.use(createSecretlessOAuthRouter({
    tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', clientId,
    publicBaseUrl: 'https://mcp-sovereign.korenet.cloud', redirectUris: [redirect],
    readAssertion: async () => 'rotating-workload-assertion',
    fetchToken: async (url, init) => { calls.push({ url, params: new URLSearchParams(init.body) }); return { ok: true, status: 200, text: async () => JSON.stringify({ access_token: 'gateway-token', refresh_token: 'refresh', token_type: 'Bearer' }) }; },
    verifyAccessToken: async () => ({ oid: 'verified-oid', scp: 'KoreNet.Read' }),
    onFailure: (action, reason) => failures.push({ action, reason }), ...overrides,
  }));
  const server = app.listen(0, '127.0.0.1');
  await new Promise(resolve => server.once('listening', resolve));
  t.after(() => new Promise(resolve => server.close(resolve)));
  const origin = `http://127.0.0.1:${server.address().port}`;
  const post = (path, body, headers = {}) => fetch(origin + path, { method: 'POST', headers: { 'Content-Type': 'application/json', ...headers }, body: JSON.stringify(body) });
  const code = { client_id: clientId, grant_type: 'authorization_code', code: 'test-code', redirect_uri: redirect, code_verifier: verifier };
  return { calls, failures, origin, post, code };
}

test('metadata routes token exchange through gateway and advertises no secret', async t => {
  const f = await fixture(t);
  const metadata = await (await fetch(f.origin + '/.well-known/oauth-authorization-server')).json();
  assert.equal(metadata.token_endpoint, 'https://mcp-sovereign.korenet.cloud/oauth/token');
  assert.deepEqual(metadata.token_endpoint_auth_methods_supported, ['none']);
  assert.deepEqual(metadata.code_challenge_methods_supported, ['S256']);
});
test('DCR returns only public client metadata and rejects unapproved callbacks', async t => {
  const f = await fixture(t);
  const res = await f.post('/oauth/register', { redirect_uris: [redirect] });
  assert.equal(res.status, 201);
  const body = await res.json();
  assert.equal(body.client_id, clientId); assert.equal(body.client_secret, undefined);
  assert.equal(body.token_endpoint_auth_method, 'none');
  assert.equal((await f.post('/oauth/register', { redirect_uris: ['https://attacker.example/callback'] })).status, 400);
  assert.equal(f.calls.length, 0);
});
test('authorization requires S256 and preserves client state', async t => {
  const f = await fixture(t);
  const q = new URLSearchParams({ client_id: clientId, response_type: 'code', redirect_uri: redirect, state: 'client-state', code_challenge_method: 'S256', code_challenge: 'c'.repeat(43) });
  const res = await fetch(f.origin + '/oauth/authorize?' + q, { redirect: 'manual' });
  assert.equal(res.status, 302); const url = new URL(res.headers.get('location'));
  assert.equal(url.hostname, 'login.microsoftonline.com'); assert.equal(url.searchParams.get('state'), 'client-state');
  q.delete('code_challenge'); assert.equal((await fetch(f.origin + '/oauth/authorize?' + q, { redirect: 'manual' })).status, 400);
});
test('code exchange injects only workload assertion and PKCE', async t => {
  const f = await fixture(t); const res = await f.post('/oauth/token', f.code);
  assert.equal(res.status, 200); assert.equal(res.headers.get('cache-control'), 'no-store');
  const p = f.calls[0].params;
  assert.equal(p.get('client_assertion'), 'rotating-workload-assertion');
  assert.equal(p.get('client_assertion_type'), 'urn:ietf:params:oauth:client-assertion-type:jwt-bearer');
  assert.equal(p.get('client_secret'), null); assert.equal(p.get('code_verifier'), verifier);
});
test('invalid grants, PKCE, callbacks, scopes and client credentials fail before exchange', async t => {
  const f = await fixture(t);
  for (const changes of [{ grant_type: 'client_credentials' }, { grant_type: 'urn:ietf:params:oauth:grant-type:jwt-bearer' }, { code_verifier: '' }, { redirect_uri: 'https://evil.example/cb' }, { client_id: 'other' }, { client_secret: 'not-accepted' }, { client_assertion: 'not-accepted' }, { scope: 'https://graph.microsoft.com/.default' }]) {
    assert.equal((await f.post('/oauth/token', { ...f.code, ...changes })).status, 400);
  }
  assert.equal((await f.post('/oauth/token', f.code, { Authorization: 'Basic test' })).status, 400);
  assert.equal(f.calls.length, 0);
});
test('refresh remains delegated and limited to gateway scopes', async t => {
  const f = await fixture(t);
  assert.equal((await f.post('/oauth/token', { client_id: clientId, grant_type: 'refresh_token', refresh_token: 'test-refresh' })).status, 200);
  assert.equal(f.calls[0].params.get('refresh_token'), 'test-refresh');
  assert.match(f.calls[0].params.get('scope'), /KoreNet.Read/);
  assert.equal(f.calls[0].params.get('client_secret'), null);
});
test('missing federation fails closed without leaking file errors or credentials', async t => {
  const f = await fixture(t, { readAssertion: async () => { throw new Error('sensitive path details'); } });
  const res = await f.post('/oauth/token', f.code);
  assert.equal(res.status, 503); assert.deepEqual(await res.json(), { error: 'temporarily_unavailable' });
  assert.equal(f.calls.length, 0); assert.equal(JSON.stringify(f.failures).includes('sensitive'), false);
});
test('wrong token audience or absent delegated scope is rejected', async t => {
  for (const claims of [null, { oid: 'app-only', roles: ['App.Role'] }]) {
    const f = await fixture(t, { verifyAccessToken: async () => claims });
    const res = await f.post('/oauth/token', f.code); assert.equal(res.status, 502);
    assert.deepEqual(await res.json(), { error: 'invalid_token_response' });
  }
});
test('upstream errors expose no upstream token-bearing descriptions', async t => {
  const f = await fixture(t, { fetchToken: async () => ({ ok: false, status: 400, text: async () => JSON.stringify({ error: 'invalid_client', error_description: 'sensitive assertion details' }) }) });
  const res = await f.post('/oauth/token', f.code); assert.deepEqual(await res.json(), { error: 'invalid_client' });
});
test('projected assertion is re-read after rotation', async t => {
  const dir = await mkdtemp(join(tmpdir(), 'gateway-oauth-')); t.after(() => rm(dir, { recursive: true }));
  const tokenFile = join(dir, 'token'); await writeFile(tokenFile, 'first.projected.token');
  const f = await fixture(t, { readAssertion: undefined, tokenFile });
  assert.equal((await f.post('/oauth/token', f.code)).status, 200);
  await writeFile(tokenFile, 'second.projected.token');
  assert.equal((await f.post('/oauth/token', f.code)).status, 200);
  assert.equal(f.calls[0].params.get('client_assertion'), 'first.projected.token');
  assert.equal(f.calls[1].params.get('client_assertion'), 'second.projected.token');
});
test('browser login uses secure cookie state and PKCE across independent replicas', async t => {
  const a = await fixture(t); const b = await fixture(t);
  const start = await fetch(a.origin + '/auth/login', { redirect: 'manual' });
  const setCookie = start.headers.get('set-cookie');
  assert.match(setCookie, /HttpOnly/); assert.match(setCookie, /Secure/); assert.match(setCookie, /SameSite=Lax/);
  const url = new URL(start.headers.get('location')); const state = url.searchParams.get('state');
  const cookie = setCookie.split(';')[0];
  const res = await fetch(b.origin + '/auth/callback?' + new URLSearchParams({ state, code: 'test-code' }), { headers: { Cookie: cookie } });
  assert.equal(res.status, 200); const html = await res.text();
  assert.match(html, /verified-oid/); assert.equal(html.includes('gateway-token'), false); assert.equal(html.includes('refresh'), false);
  const sentVerifier = b.calls[0].params.get('code_verifier');
  assert.equal(createHash('sha256').update(sentVerifier).digest('base64url'), url.searchParams.get('code_challenge'));
});
test('browser callback rejects missing, expired and mismatched state before exchange', async t => {
  const f = await fixture(t);
  for (const cookie of ['', Buffer.from(JSON.stringify({ state: 'other', verifier, created: Date.now() })).toString('base64url'), Buffer.from(JSON.stringify({ state: 's', verifier, created: 1 })).toString('base64url')]) {
    const res = await fetch(f.origin + '/auth/callback?state=s&code=test-code', { headers: { Cookie: '__Host-korenet-oauth=' + cookie } });
    assert.equal(res.status, 400);
  }
  assert.equal(f.calls.length, 0);
});
test('callback allowlist rejects non-HTTPS, credentials and wildcard interpretations', () => {
  for (const raw of ['{}', '["https://*.example.com/cb"]', '["http://example.com/cb"]', '["https://user:password@example.com/cb"]', '["https://example.com/cb#fragment"]']) assert.throws(() => parseRedirectUris(raw));
  assert.deepEqual(parseRedirectUris('["https://example.com/callback"]'), ['https://example.com/callback']);
});



test('discovery uses the gateway issuer and only registered Entra scope URIs', async t => {
  const f = await fixture(t);
  const metadata = await (await fetch(f.origin + '/.well-known/oauth-authorization-server')).json();
  assert.equal(metadata.issuer, 'https://mcp-sovereign.korenet.cloud');
  assert.equal(metadata.registration_endpoint, undefined);
  assert.ok(metadata.scopes_supported.includes(`api://${clientId}/KoreNet.Read`));
  assert.ok(metadata.scopes_supported.includes(`api://${clientId}/KoreNet.Write`));
  assert.ok(!metadata.scopes_supported.some(s => s.startsWith('https://mcp-sovereign.korenet.cloud/KoreNet.')));
  const resource = await (await fetch(f.origin + '/.well-known/oauth-protected-resource/mcp')).json();
  assert.deepEqual(resource.authorization_servers, [metadata.issuer]);
  assert.deepEqual(resource.scopes_supported, [`api://${clientId}/KoreNet.Read`, `api://${clientId}/KoreNet.Write`]);
});

test('legacy scope aliases are normalized before authorization and token redemption', async t => {
  const f = await fixture(t);
  const legacy = 'openid https://mcp-sovereign.korenet.cloud/KoreNet.Read';
  const q = new URLSearchParams({ client_id: clientId, response_type: 'code', redirect_uri: redirect, state: 'client-state', code_challenge_method: 'S256', code_challenge: 'c'.repeat(43), scope: legacy });
  const auth = await fetch(f.origin + '/oauth/authorize?' + q, { redirect: 'manual' });
  assert.equal(auth.status, 302);
  assert.equal(new URL(auth.headers.get('location')).searchParams.get('scope'), `openid api://${clientId}/KoreNet.Read`);
  assert.equal((await f.post('/oauth/token', { ...f.code, scope: legacy })).status, 200);
  assert.equal(f.calls[0].params.get('scope'), `openid api://${clientId}/KoreNet.Read`);
  const start = await fetch(f.origin + '/auth/login', { redirect: 'manual' });
  const scope = new URL(start.headers.get('location')).searchParams.get('scope');
  assert.ok(scope.includes(`api://${clientId}/KoreNet.Read`));
  assert.ok(!scope.includes('https://mcp-sovereign.korenet.cloud/KoreNet.'));
});

test('gateway mounts secretless OAuth before legacy routes when explicitly enabled', async t => {
  const keys = ['SOVEREIGN_SECRETLESS_OAUTH_ENABLED', 'ENTRA_TENANT_ID', 'ENTRA_CLIENT_ID', 'OAUTH_REDIRECT_URIS', 'AZURE_FEDERATED_TOKEN_FILE'];
  const previous = Object.fromEntries(keys.map(key => [key, process.env[key]]));
  t.after(() => {
    for (const key of keys) {
      if (previous[key] === undefined) delete process.env[key];
      else process.env[key] = previous[key];
    }
  });
  process.env.SOVEREIGN_SECRETLESS_OAUTH_ENABLED = 'true';
  process.env.ENTRA_TENANT_ID = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
  process.env.ENTRA_CLIENT_ID = clientId;
  process.env.OAUTH_REDIRECT_URIS = JSON.stringify([redirect]);
  delete process.env.AZURE_FEDERATED_TOKEN_FILE;
  const { app } = require('../dist/index.js');
  const server = app.listen(0, '127.0.0.1');
  await new Promise(resolve => server.once('listening', resolve));
  t.after(() => new Promise(resolve => server.close(resolve)));
  const origin = `http://127.0.0.1:${server.address().port}`;
  const metadata = await (await fetch(origin + '/.well-known/oauth-authorization-server')).json();
  assert.equal(metadata.token_endpoint, 'https://mcp-sovereign.korenet.cloud/oauth/token');
  assert.deepEqual(metadata.token_endpoint_auth_methods_supported, ['none']);
  assert.equal(metadata.registration_endpoint, undefined);
  const post = (path, body) => fetch(origin + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const rejected = await post('/oauth/register', { redirect_uris: ['https://evil.example/callback'] });
  assert.equal(rejected.status, 400);
  const unavailable = await post('/oauth/token', { client_id: clientId, grant_type: 'authorization_code', code: 'test-code', redirect_uri: redirect, code_verifier: verifier });
  assert.equal(unavailable.status, 503);
  assert.deepEqual(await unavailable.json(), { error: 'temporarily_unavailable' });
});
