import { afterEach, describe, expect, it, jest } from '@jest/globals';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { getFleetBearerToken, resetFleetTokenCacheForTests } from './fleetTokenProvider';

const tokenDir = mkdtempSync(join(tmpdir(), 'fleet-caller-'));
const callerTokenFile = join(tokenDir, 'token');
writeFileSync(callerTokenFile, 'projected.sa.token\n');

function makeJwt(expSecondsFromNow: number): string {
  const header = Buffer.from(JSON.stringify({ alg: 'RS256', typ: 'JWT' })).toString('base64url');
  const payload = Buffer.from(
    JSON.stringify({
      sub: 'mcp-atomic-settlement',
      iss: 'https://auth.korenet.cloud',
      aud: 'korenet-fleet',
      exp: Math.floor(Date.now() / 1000) + expSecondsFromNow,
    }),
  ).toString('base64url');
  return `${header}.${payload}.signature`;
}

function issuanceResponse(token: string): Response {
  return new Response(
    JSON.stringify({
      access_token: token,
      claims: { iss: 'https://auth.korenet.cloud', aud: 'korenet-fleet' },
    }),
    { status: 201 },
  );
}

const baseOptions = {
  issuanceUrl: 'http://jwt-issuance-service',
  subject: 'mcp-atomic-settlement',
  audience: 'korenet-fleet',
  role: 'execution_agent',
  timeoutMs: 5000,
  callerTokenFile,
};

describe('fleet RS256 token provider', () => {
  afterEach(() => {
    jest.restoreAllMocks();
    resetFleetTokenCacheForTests();
  });

  it('requests a short-lived execution_agent token for korenet-fleet', async () => {
    const fetchMock = jest.spyOn(globalThis, 'fetch').mockResolvedValue(issuanceResponse(makeJwt(300)));
    await expect(getFleetBearerToken({ ...baseOptions })).resolves.toBeTruthy();
    const request = fetchMock.mock.calls[0];
    expect(((request[1] as RequestInit).headers as Record<string, string>).Authorization).toBe('Bearer projected.sa.token');
    const body = JSON.parse(String((request[1] as RequestInit).body));
    expect(body).toMatchObject({
      subject: 'mcp-atomic-settlement',
      role: 'execution_agent',
      expiresInSeconds: 300,
      audience: 'korenet-fleet',
    });
  });

  it('caches the token across calls while it is comfortably valid', async () => {
    const fetchMock = jest.spyOn(globalThis, 'fetch').mockResolvedValue(issuanceResponse(makeJwt(300)));
    const first = await getFleetBearerToken({ ...baseOptions });
    const second = await getFleetBearerToken({ ...baseOptions });
    expect(second).toBe(first);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('re-mints when the cached token is inside the refresh margin', async () => {
    const fetchMock = jest
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(issuanceResponse(makeJwt(20))) // inside 30s margin — not cached
      .mockResolvedValueOnce(issuanceResponse(makeJwt(300)));
    await getFleetBearerToken({ ...baseOptions });
    await getFleetBearerToken({ ...baseOptions });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it('shares a single in-flight mint across concurrent callers', async () => {
    let resolveFetch: ((r: Response) => void) | undefined;
    let fetchCalledResolve: (() => void) | undefined;
    const fetchCalled = new Promise<void>((resolve) => {
      fetchCalledResolve = resolve;
    });
    const fetchMock = jest.spyOn(globalThis, 'fetch').mockImplementation(
      () =>
        new Promise<Response>((resolve) => {
          resolveFetch = resolve;
          fetchCalledResolve?.();
        }) as Promise<Response>,
    );
    const pending = [getFleetBearerToken({ ...baseOptions }), getFleetBearerToken({ ...baseOptions })];
    // Wait until the mint has actually reached the fetch call (the caller-token
    // read completes first), then resolve it.
    await fetchCalled;
    resolveFetch?.(issuanceResponse(makeJwt(300)));
    const [a, b] = await Promise.all(pending);
    expect(a).toBe(b);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('fails closed without a caller token — no issuance request is made', async () => {
    const fetchMock = jest.spyOn(globalThis, 'fetch');
    await expect(getFleetBearerToken({ ...baseOptions, callerTokenFile: join(tokenDir, 'missing') })).rejects.toThrow(
      /caller token unreadable/,
    );
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('fails closed when the issuer returns the wrong audience', async () => {
    jest.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({
          access_token: makeJwt(300),
          claims: { iss: 'https://auth.korenet.cloud', aud: 'korenet-agents' },
        }),
        { status: 201 },
      ),
    );
    await expect(getFleetBearerToken({ ...baseOptions })).rejects.toThrow(/unexpected claims/);
  });

  it('fails closed when issuance returns a non-2xx status', async () => {
    jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('caller policy unavailable', { status: 503 }));
    await expect(getFleetBearerToken({ ...baseOptions })).rejects.toThrow(/HTTP 503/);
  });

  it('honours the explicit bearer override without contacting the issuer', async () => {
    const fetchMock = jest.spyOn(globalThis, 'fetch');
    await expect(getFleetBearerToken({ ...baseOptions, explicitBearer: 'override-token' })).resolves.toBe('override-token');
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
