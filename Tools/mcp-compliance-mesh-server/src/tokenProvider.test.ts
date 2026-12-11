import { afterEach, describe, expect, it, jest } from '@jest/globals';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { getAcmBearerToken } from './acmTokenProvider';

const tokenDir = mkdtempSync(join(tmpdir(), 'acm-caller-'));
const callerTokenFile = join(tokenDir, 'token');
writeFileSync(callerTokenFile, 'projected.sa.token\n');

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
      callerTokenFile,
    })).resolves.toBe('header.payload.signature');
    const request = fetchMock.mock.calls[0];
    expect(((request[1] as RequestInit).headers as Record<string, string>).Authorization).toBe('Bearer projected.sa.token');
    const body = JSON.parse(String((request[1] as RequestInit).body));
    expect(body).toMatchObject({
      subject: 'mcp-compliance-mesh',
      role: 'assist',
      expiresInSeconds: 300,
      audience: 'korenet-fleet',
    });
  });

  it('fails closed without a caller token', async () => {
    const fetchMock = jest.spyOn(globalThis, 'fetch');
    await expect(getAcmBearerToken({
      issuanceUrl: 'http://jwt-issuance-service',
      subject: 'mcp-compliance-mesh',
      audience: 'korenet-fleet',
      timeoutMs: 5000,
      callerTokenFile: join(tokenDir, 'missing'),
    })).rejects.toThrow(/caller token unreadable/);
    expect(fetchMock).not.toHaveBeenCalled();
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
      callerTokenFile,
    })).rejects.toThrow(/unexpected claims/);
  });
});
