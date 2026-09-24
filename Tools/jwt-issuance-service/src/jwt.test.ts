import { describe, expect, it } from '@jest/globals';
import { exportPKCS8, generateKeyPair, decodeProtectedHeader, decodeJwt } from 'jose';
import { issueToken } from './jwt';

describe('issueToken audience contract', () => {
  it('issues RS256 for the allowlisted korenet-fleet audience', async () => {
    const { privateKey } = await generateKeyPair('RS256', { modulusLength: 2048 });
    process.env.JWT_PRIVATE_KEY_PEM = await exportPKCS8(privateKey);
    process.env.JWT_ISSUER = 'https://auth.korenet.cloud';

    const issued = await issueToken({
      subject: 'mcp-compliance-mesh',
      role: 'assist',
      expiresInSeconds: 300,
      audience: 'korenet-fleet',
    });

    expect(decodeProtectedHeader(issued.token).alg).toBe('RS256');
    expect(decodeJwt(issued.token)).toMatchObject({
      sub: 'mcp-compliance-mesh',
      iss: 'https://auth.korenet.cloud',
      aud: 'korenet-fleet',
      role: 'assist',
    });
  });
});