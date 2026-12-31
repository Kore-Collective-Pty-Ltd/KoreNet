import express from 'express';
import type { Request, Response } from 'express';
import { readFile } from 'node:fs/promises';
import { createHash, randomBytes, timingSafeEqual } from 'node:crypto';

type TokenResponse = { ok: boolean; status: number; text(): Promise<string> };
export type SecretlessOAuthOptions = {
  tenantId: string;
  clientId: string;
  publicBaseUrl: string;
  redirectUris: string[];
  tokenFile?: string;
  executeScopeRegistered?: boolean;
  readAssertion?: () => Promise<string>;
  fetchToken?: (url: string, init: RequestInit) => Promise<TokenResponse>;
  verifyAccessToken: (token: string) => Promise<Record<string, unknown> | null>;
  onFailure: (action: string, reason: string) => void;
};

const COOKIE = '__Host-korenet-oauth';
const TTL = 600;
const VERIFIER = /^[A-Za-z0-9._~-]{43,128}$/;
const CHALLENGE = /^[A-Za-z0-9_-]{43}$/;
const GUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
function field(value: unknown): string { return typeof value === 'string' ? value : ''; }
function equal(a: string, b: string): boolean {
  return a.length === b.length && timingSafeEqual(Buffer.from(a), Buffer.from(b));
}
function escape(value: unknown): string {
  return String(value).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]!));
}
function exactHttpsUri(value: string): boolean {
  try { const url = new URL(value); return url.protocol === 'https:' && !url.hostname.includes('*') && !url.username && !url.password && !url.hash && url.href === value; }
  catch { return false; }
}
export function parseRedirectUris(raw = '[]'): string[] {
  const parsed: unknown = JSON.parse(raw);
  if (!Array.isArray(parsed) || parsed.some(uri => typeof uri !== 'string' || !exactHttpsUri(uri))) {
    throw new Error('OAUTH_REDIRECT_URIS must be an array of exact HTTPS callback URLs');
  }
  return [...new Set(parsed as string[])];
}

/** The gateway authenticates to Entra with the projected AKS assertion, never a client secret.
 * Public MCP clients supply PKCE, not the gateway's workload identity. Entra validates
 * the assertion against a federated credential ON THE EXISTING ENTRA APP registration.
 */
export function createSecretlessOAuthRouter(options: SecretlessOAuthOptions): express.Router {
  const router = express.Router();
  const base = options.publicBaseUrl.replace(/\/+$/, '');
  if (!exactHttpsUri(base + '/') || !GUID.test(options.tenantId) || !GUID.test(options.clientId)) {
    throw new Error('Secretless OAuth requires HTTPS and explicit Entra tenant/client IDs');
  }
  const callbacks = new Set(parseRedirectUris(JSON.stringify(options.redirectUris)));
  const callback = `${base}/auth/callback`;
  const authority = `https://login.microsoftonline.com/${options.tenantId}/oauth2/v2.0`;
  const scopes = ['openid', 'profile', 'email', 'offline_access', `api://${options.clientId}/KoreNet.Read`, `api://${options.clientId}/KoreNet.Write`];
  const advertisedScopes = [...scopes, ...(options.executeScopeRegistered === true ? [`api://${options.clientId}/KoreNet.Execute`] : [])];
  const allowedScopes = new Set([...advertisedScopes, `${base}/KoreNet.Read`, `${base}/KoreNet.Write`, ...(options.executeScopeRegistered === true ? [`${base}/KoreNet.Execute`] : [])]);
  const readAssertion = options.readAssertion ?? (async () => {
    if (!options.tokenFile) throw new Error('Workload identity token file is not configured');
    // Re-read on every exchange: the AKS webhook rotates the projected token.
    const assertion = (await readFile(options.tokenFile, 'utf8')).trim();
    if (!assertion || assertion.length > 32768 || assertion.split('.').length !== 3) throw new Error('Workload assertion unavailable');
    return assertion;
  });
  const fetchToken = options.fetchToken ?? (async (url, init) => await fetch(url, init));
  function scope(value: unknown): string {
    const requested = field(value) || scopes.join(' ');
    if (requested.split(/\s+/).some(item => !allowedScopes.has(item))) throw new Error('invalid_scope');
    // Existing HTTPS aliases are accepted locally, but Entra exposes only the app URI.
    return [...new Set(requested.split(/\s+/).map(item => item.replace(`${base}/KoreNet.`, `api://${options.clientId}/KoreNet.`)))].join(' ');
  }
  function fail(res: Response, status: number, error: string): void {
    res.status(status).json({ error });
  }
  function report(action: string, reason: string): void { options.onFailure(action, reason); }
  async function exchange(body: Record<string, unknown>, internal = false): Promise<{ status: number; body: Record<string, unknown> }> {
    const grant = field(body.grant_type);
    if (!['authorization_code', 'refresh_token'].includes(grant)) throw new Error('unsupported_grant_type');
    if (body.client_id !== options.clientId || body.client_secret || body.client_assertion || body.assertion) throw new Error('invalid_client');
    const params = new URLSearchParams({ client_id: options.clientId, grant_type: grant, scope: scope(body.scope) });
    if (grant === 'authorization_code') {
      const redirect = field(body.redirect_uri);
      if (!(internal ? redirect === callback : callbacks.has(redirect))) throw new Error('invalid_redirect_uri');
      if (!field(body.code) || !VERIFIER.test(field(body.code_verifier))) throw new Error('invalid_request');
      params.set('code', field(body.code));
      params.set('redirect_uri', redirect);
      params.set('code_verifier', field(body.code_verifier));
    } else {
      if (!field(body.refresh_token)) throw new Error('invalid_request');
      params.set('refresh_token', field(body.refresh_token));
    }
    params.set('client_assertion_type', 'urn:ietf:params:oauth:client-assertion-type:jwt-bearer');
    params.set('client_assertion', await readAssertion());
    const response = await fetchToken(`${authority}/token`, {
      method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: params.toString(), signal: AbortSignal.timeout(15000),
    });
    const result = JSON.parse(await response.text()) as Record<string, unknown>;
    if (!response.ok) {
      // Do not return upstream descriptions, assertions or token-bearing diagnostics.
      const upstreamError = field(result.error);
      return { status: 400, body: { error: /^[a-z_]+$/.test(upstreamError) ? upstreamError : 'server_error' } };
    }
    const token = field(result.access_token);
    const claims = token ? await options.verifyAccessToken(token) : null;
    if (params.get('scope')?.split(' ').includes(`api://${options.clientId}/KoreNet.Execute`) &&
        !field(claims?.scp).split(/\s+/).includes('KoreNet.Execute')) {
      return { status: 502, body: { error: 'invalid_token_response' } };
    }
    if (!claims || !field(claims.scp).split(' ').some(s => s === 'KoreNet.Read' || s === 'KoreNet.Write')) {
      return { status: 502, body: { error: 'invalid_token_response' } };
    }
    return { status: 200, body: result };
  }
  router.use(['/oauth', '/auth'], (_req, res, next) => {
    res.set({ 'Cache-Control': 'no-store', Pragma: 'no-cache', 'Referrer-Policy': 'no-referrer' }); next();
  });
  router.get(['/.well-known/oauth-protected-resource', '/.well-known/oauth-protected-resource/mcp'], (_req, res) => res.json({
    resource: base, authorization_servers: [base], scopes_supported: advertisedScopes.slice(4), bearer_methods_supported: ['header'],
    resource_name: 'KoreNet Sovereign Intelligence',
  }));
  router.get('/.well-known/oauth-authorization-server', (_req, res) => res.json({
    issuer: base,
    authorization_endpoint: `${base}/oauth/authorize`, token_endpoint: `${base}/oauth/token`,
    // Clients use the existing app explicitly; do not imply open dynamic registration.
    scopes_supported: advertisedScopes,
    response_types_supported: ['code'], grant_types_supported: ['authorization_code', 'refresh_token'],
    code_challenge_methods_supported: ['S256'], token_endpoint_auth_methods_supported: ['none'],
  }));
  router.post('/oauth/register', express.json({ limit: '16kb' }), (req, res) => {
    const b = req.body ?? {};
    if (b.grant_type) return fail(res, 400, 'unsupported_grant_type');
    if (b.token_endpoint_auth_method && b.token_endpoint_auth_method !== 'none') return fail(res, 400, 'invalid_client_metadata');
    if (!Array.isArray(b.redirect_uris) || !b.redirect_uris.length || b.redirect_uris.some((uri: unknown) => typeof uri !== 'string' || !callbacks.has(uri))) {
      return fail(res, 400, 'invalid_redirect_uri');
    }
    res.status(201).json({ client_id: options.clientId, redirect_uris: b.redirect_uris,
      token_endpoint_auth_method: 'none', grant_types: ['authorization_code', 'refresh_token'], response_types: ['code'], scope: scopes.join(' ') });
  });
  router.get('/oauth/authorize', (req, res) => {
    const q = req.query;
    if (q.client_id !== options.clientId) return fail(res, 400, 'invalid_client');
    const redirect = field(q.redirect_uri);
    if (!callbacks.has(redirect)) return fail(res, 400, 'invalid_redirect_uri');
    if (q.response_type !== 'code' || q.code_challenge_method !== 'S256' || !CHALLENGE.test(field(q.code_challenge)) || !field(q.state)) return fail(res, 400, 'invalid_request');
    try {
      const params = new URLSearchParams({ client_id: options.clientId, response_type: 'code', redirect_uri: redirect,
        response_mode: 'query', scope: scope(q.scope), state: field(q.state), code_challenge: field(q.code_challenge), code_challenge_method: 'S256' });
      for (const key of ['nonce', 'login_hint', 'domain_hint']) if (field(q[key])) params.set(key, field(q[key]));
      if (q.prompt === 'select_account') params.set('prompt', 'select_account');
      res.redirect(`${authority}/authorize?${params}`);
    } catch { fail(res, 400, 'invalid_scope'); }
  });
  router.post('/oauth/token', express.urlencoded({ extended: false, limit: '32kb' }), express.json({ limit: '32kb' }), async (req, res) => {
    if (req.headers.authorization) return fail(res, 400, 'invalid_client');
    try {
      const result = await exchange(req.body ?? {});
      if (result.status !== 200) report('token_exchange', field(result.body.error));
      res.status(result.status).json(result.body);
    } catch (error) {
      const message = error instanceof Error ? error.message : '';
      const expected = ['invalid_client', 'unsupported_grant_type', 'invalid_redirect_uri', 'invalid_request', 'invalid_scope'].includes(message);
      report('token_exchange', expected ? message : 'workload_identity_or_upstream_unavailable');
      fail(res, expected ? 400 : 503, expected ? message : 'temporarily_unavailable');
    }
  });
  router.get('/auth', (_req, res) => res.type('html').send('<h1>KoreNet Sovereign Intelligence</h1><p>Entra user sign-in with PKCE; gateway authentication uses workload identity.</p><a href="/auth/login">Sign in with Microsoft</a>'));
  router.get('/auth/login', (req, res) => {
    const state = randomBytes(32).toString('base64url');
    const verifier = randomBytes(32).toString('base64url');
    const cookie = Buffer.from(JSON.stringify({ state, verifier, created: Date.now() })).toString('base64url');
    // Host-only, Secure, HttpOnly double-submit state works across replicas without a loaded signing secret.
    res.cookie(COOKIE, cookie, { httpOnly: true, secure: true, sameSite: 'lax', path: '/', maxAge: TTL * 1000 });
    const params = new URLSearchParams({ client_id: options.clientId, response_type: 'code', redirect_uri: callback,
      response_mode: 'query', scope: scopes.join(' '), state,
      code_challenge: createHash('sha256').update(verifier).digest('base64url'), code_challenge_method: 'S256' });
    if (req.query.switch === '1') params.set('prompt', 'select_account');
    res.redirect(`${authority}/authorize?${params}`);
  });
  router.get('/auth/callback', async (req: Request, res: Response) => {
    const cookie = req.headers.cookie?.split(';').map(c => c.trim()).find(c => c.startsWith(COOKIE + '='))?.slice(COOKIE.length + 1);
    res.clearCookie(COOKIE, { httpOnly: true, secure: true, sameSite: 'lax', path: '/' });
    try {
      const session = JSON.parse(Buffer.from(decodeURIComponent(cookie ?? ''), 'base64url').toString()) as Record<string, unknown>;
      const age = Date.now() - Number(session.created);
      if (!field(req.query.state) || !equal(field(req.query.state), field(session.state)) || !Number.isFinite(age) || age < 0 || age > TTL * 1000) throw new Error('invalid_state');
      if (req.query.error) throw new Error('entra_sign_in_failed');
      const result = await exchange({ client_id: options.clientId, grant_type: 'authorization_code',
        code: field(req.query.code), redirect_uri: callback, code_verifier: field(session.verifier) }, true);
      if (result.status !== 200) throw new Error('token_exchange_failed');
      const claims = await options.verifyAccessToken(field(result.body.access_token));
      if (!claims) throw new Error('invalid_token_response');
      // Verified access-token identity only; never display access/refresh/id tokens.
      const identity = claims.preferred_username ?? claims.upn ?? claims.oid ?? claims.sub ?? 'verified user';
      res.type('html').send(`<h1>Signed in</h1><p>${escape(identity)}</p><p>Entra identity verified. Complete Connect in ChatGPT separately to establish its connection.</p>`);
    } catch {
      report('interactive_login', 'sign_in_or_exchange_failed');
      res.status(400).type('html').send('<h1>Sign-in not completed</h1><p>Check Entra sign-in logs and workload federation configuration.</p><a href="/auth/login">Restart sign-in</a>');
    }
  });
  router.get('/auth/logout', (_req, res) => {
    res.clearCookie(COOKIE, { httpOnly: true, secure: true, sameSite: 'lax', path: '/' });
    res.redirect(`${authority}/logout?post_logout_redirect_uri=${encodeURIComponent(`${base}/auth`)}`);
  });
  return router;
}

