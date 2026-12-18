import express from 'express';
import { randomBytes, randomUUID, createHash } from 'node:crypto';
import { generateKeyPair, exportJWK, SignJWT } from 'jose';
import { resolve } from 'node:path';
import { createApp, createVerifier } from '../server/app.mjs';
import { Store } from '../server/store.mjs';

const base = 'http://127.0.0.1:5196';
const issuer = `${base}/oidc`;
const { publicKey, privateKey } = await generateKeyPair('RS256');
const publicJwk = { ...await exportJWK(publicKey), kid: 'isolated-test-key', use: 'sig', alg: 'RS256' };
const store = new Store(':memory:', randomBytes(32), 30);
const pending = new Map();
const codes = new Map();
const config = { ready: true, issuer, jwksUri: `${issuer}/keys`, audience: 'test-kyc-api', tenantId: 'test-tenant',
  apiScope: 'Kyc.Access', clientId: 'isolated-test-client', oidcScope: 'openid Kyc.Access',
  webRedirectUri: `${base}/auth/callback`, origins: [base], noticeVersion: 'automated-test-v1',
  privacyNotice: 'Fictional automated test notice. Do not enter real personal information.', retentionDays: 30 };
const app = express();
app.get('/oidc/.well-known/openid-configuration', (_req, res) => res.json({ issuer,
  authorization_endpoint: `${issuer}/authorize`, token_endpoint: `${issuer}/token`, jwks_uri: config.jwksUri,
  response_types_supported: ['code'], subject_types_supported: ['public'],
  id_token_signing_alg_values_supported: ['RS256'], code_challenge_methods_supported: ['S256'],
  token_endpoint_auth_methods_supported: ['none'], scopes_supported: ['openid', 'Kyc.Access'] }));
app.get('/oidc/keys', (_req, res) => res.json({ keys: [publicJwk] }));
app.get('/oidc/authorize', (req, res) => {
  if (req.query.redirect_uri !== config.webRedirectUri || req.query.client_id !== config.clientId ||
      req.query.code_challenge_method !== 'S256') return res.sendStatus(400);
  const id = randomUUID();
  pending.set(id, req.query);
  res.type('html').send(`<html><body><h1>Isolated test identity provider</h1><form method="post" action="/oidc/authorize/${id}"><button name="subject" value="applicant">Test applicant</button><button name="subject" value="reviewer">Test reviewer</button></form></body></html>`);
});
app.post('/oidc/authorize/:id', express.urlencoded({ extended: false }), (req, res) => {
  const params = pending.get(req.params.id);
  pending.delete(req.params.id);
  if (!params || !['applicant', 'reviewer'].includes(req.body.subject)) return res.sendStatus(400);
  const code = randomUUID();
  codes.set(code, { ...params, subject: req.body.subject });
  res.redirect(`${config.webRedirectUri}?${new URLSearchParams({ code, state: params.state })}`);
});
app.post('/oidc/token', express.urlencoded({ extended: false }), async (req, res) => {
  const params = codes.get(req.body.code);
  codes.delete(req.body.code);
  if (!params || req.body.client_id !== config.clientId || req.body.redirect_uri !== config.webRedirectUri ||
      createHash('sha256').update(req.body.code_verifier || '').digest('base64url') !== params.code_challenge) return res.sendStatus(400);
  const sign = (claims, audience) => new SignJWT(claims).setProtectedHeader({ alg: 'RS256', kid: publicJwk.kid })
    .setIssuer(issuer).setAudience(audience).setSubject(params.subject).setIssuedAt().setExpirationTime('10m').sign(privateKey);
  res.json({ token_type: 'Bearer', expires_in: 600, scope: 'openid Kyc.Access',
    access_token: await sign({ tid: 'test-tenant', scp: 'Kyc.Access', roles: [params.subject === 'reviewer' ? 'Kyc.Reviewer' : 'Kyc.Applicant'] }, config.audience),
    id_token: await sign({ ...(params.nonce ? { nonce: params.nonce } : {}) }, config.clientId) });
});
app.use(createApp({ config, store, verifyToken: createVerifier(config), log: () => {} }));
app.use(express.static(resolve('dist')));
app.get('/{*path}', (_req, res) => res.sendFile(resolve('dist/index.html')));
const server = app.listen(5196, '127.0.0.1');
for (const signal of ['SIGTERM', 'SIGINT']) process.on(signal, () => server.close(() => { store.close(); process.exit(0); }));