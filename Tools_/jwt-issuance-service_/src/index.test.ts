import { afterAll, beforeAll, describe, expect, it } from '@jest/globals';
import type { AddressInfo } from 'net';
import type { Server } from 'http';
import { exportPKCS8, generateKeyPair, decodeJwt } from 'jose';
import { app, setTokenReviewer } from './index';
import { loadCallerPolicy, isAuthorised, bearerToken } from './callerAuth';

const ACM = 'system:serviceaccount:default:omega10-acm';
const POLICY = JSON.stringify({ [ACM]: { subjects: ['mcp-compliance-mesh'], roles: ['assist'], audiences: ['korenet-fleet'] } });
const okRequest = { subject: 'mcp-compliance-mesh', role: 'assist', audience: 'korenet-fleet' };

let server: Server;
let base: string;

async function mint(body: unknown, auth?: string): Promise<{ status: number; json: Record<string, unknown> }> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (auth) headers.Authorization = auth;
  const res = await fetch(`${base}/auth/token`, { method: 'POST', headers, body: JSON.stringify(body) });
  return { status: res.status, json: (await res.json()) as Record<string, unknown> };
}

beforeAll(async () => {
  const { privateKey } = await generateKeyPair('RS256', { modulusLength: 2048 });
  process.env.JWT_PRIVATE_KEY_PEM = await exportPKCS8(privateKey);
  process.env.JWT_ISSUER = 'https://auth.korenet.cloud';
  delete process.env.SERVICE_BUS_NAMESPACE;
  setTokenReviewer(async (token, audience) => {
    if (audience !== 'jwt-issuance') return null;
    if (token === 'acm-sa-token') return ACM;
    if (token === 'other-sa-token') return 'system:serviceaccount:default:other';
    if (token === 'boom') throw new Error('api server down');
    return null;
  });
  server = app.listen(0);
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});

afterAll(() => {
  server.close();
});

describe('POST /auth/token caller authentication', () => {
  it('refuses every request when no caller policy is configured', async () => {
    delete process.env.JWT_ISSUANCE_CALLERS;
    const r = await mint(okRequest, 'Bearer acm-sa-token');
    expect(r.status).toBe(503);
    expect(r.json.error).toBe('caller_policy_unavailable');
    expect(r.json.correlationId).toBeTruthy();
  });

  it('refuses a malformed caller policy', async () => {
    process.env.JWT_ISSUANCE_CALLERS = '{"not-a-serviceaccount":{"subjects":["x"],"roles":["assist"],"audiences":["korenet-fleet"]}}';
    expect((await mint(okRequest, 'Bearer acm-sa-token')).status).toBe(503);
  });

  describe('with a caller policy', () => {
    beforeAll(() => {
      process.env.JWT_ISSUANCE_CALLERS = POLICY;
    });

    it('rejects a request without a caller credential', async () => {
      const r = await mint(okRequest);
      expect(r.status).toBe(401);
      expect(r.json.error).toBe('caller_unauthenticated');
    });

    it('rejects a credential TokenReview does not authenticate', async () => {
      expect((await mint(okRequest, 'Bearer forged')).status).toBe(401);
    });

    it('fails closed when TokenReview is unavailable', async () => {
      const r = await mint(okRequest, 'Bearer boom');
      expect(r.status).toBe(503);
      expect(r.json.error).toBe('caller_review_unavailable');
    });

    it('rejects an authenticated caller that is not allowlisted', async () => {
      const r = await mint(okRequest, 'Bearer other-sa-token');
      expect(r.status).toBe(403);
      expect(r.json.error).toBe('caller_forbidden');
    });

    it.each([
      ['subject', { ...okRequest, subject: 'agent:benjii@korenet.cloud' }],
      ['role', { ...okRequest, role: 'orchestration_lead' }],
      ['audience', { ...okRequest, audience: 'korenet-agents' }],
    ])('rejects an allowlisted caller asking for another %s', async (_name, body) => {
      expect((await mint(body, 'Bearer acm-sa-token')).status).toBe(403);
    });

    it('rejects the default audience when the caller did not ask for an allowlisted one', async () => {
      const { audience: _omit, ...noAudience } = okRequest;
      expect((await mint(noAudience, 'Bearer acm-sa-token')).status).toBe(403);
    });

    it('issues the token for an allowlisted caller, subject, role and audience', async () => {
      const r = await mint(okRequest, 'Bearer acm-sa-token');
      expect(r.status).toBe(201);
      expect(decodeJwt(String(r.json.access_token))).toMatchObject({
        sub: 'mcp-compliance-mesh',
        role: 'assist',
        aud: 'korenet-fleet',
        iss: 'https://auth.korenet.cloud',
      });
    });
  });
});

describe('callerAuth helpers', () => {
  it('parses a valid policy and authorises only exact grants', () => {
    const policy = loadCallerPolicy(POLICY)!;
    expect(isAuthorised(policy, ACM, okRequest)).toBe(true);
    expect(isAuthorised(policy, 'system:serviceaccount:default:x', okRequest)).toBe(false);
  });

  it.each(['', 'not json', '[]', '{}', '{"system:serviceaccount:a:b":{"subjects":[],"roles":["r"],"audiences":["a"]}}'])(
    'rejects invalid policy %p',
    (raw) => expect(loadCallerPolicy(raw)).toBeNull(),
  );

  it('extracts only well-formed bearer tokens', () => {
    expect(bearerToken('Bearer abc')).toBe('abc');
    expect(bearerToken('Basic abc')).toBeNull();
    expect(bearerToken('Bearer a b')).toBeNull();
    expect(bearerToken(undefined)).toBeNull();
  });
});
