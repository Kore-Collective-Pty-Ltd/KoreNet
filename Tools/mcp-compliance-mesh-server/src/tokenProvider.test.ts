import { afterEach, describe, expect, it, jest } from '@jest/globals';
import { getAcmBearerToken } from './acmTokenProvider';

describe('ACM RS256 token provider', () => {
  afterEach(() => {
    jest.restoreAllMocks();
    jest.resetModules();
  });

  it('requests a short-lived assist token for korenet-fleet', async () => {
    const fetchMock = jest.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({
        access_token: 'header.payload.signature',
        claims: { iss: 'https://auth.korenet.cloud', aud: 'korenet-fleet' },
      }), { status: 201 }),
    );
    await expect(getAcmBearerToken({
      issuanceUrl: 'http://jwt-issuance-service',
      subject: 'mcp-compliance-mesh',
      audience: 'korenet-fleet',
      timeoutMs: 5000,
    })).resolves.toBe('header.payload.signature');
    const request = fetchMock.mock.calls[0];
    const body = JSON.parse(String((request[1] as RequestInit).body));
    expect(body).toMatchObject({
      subject: 'mcp-compliance-mesh',
      role: 'assist',
      expiresInSeconds: 300,
      audience: 'korenet-fleet',
    });
  });

  it('fails closed when the issuer returns the wrong audience', async () => {
    jest.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({
        access_token: 'header.payload.signature',
        claims: { iss: 'https://auth.korenet.cloud', aud: 'korenet-agents' },
      }), { status: 201 }),
    );
    await expect(getAcmBearerToken({
      issuanceUrl: 'http://jwt-issuance-service',
      subject: 'mcp-compliance-mesh',
      audience: 'korenet-fleet',
      timeoutMs: 5000,
    })).rejects.toThrow(/unexpected claims/);
  });
});