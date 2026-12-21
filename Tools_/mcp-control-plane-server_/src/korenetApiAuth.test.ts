import { describe, expect, it, jest } from '@jest/globals';
import { getKoreNetApiBearer, mintKoreNetJwt } from './korenetApiAuth';

describe('KoreNet API authentication', () => {
  it('prefers an explicitly supplied bearer', async () => {
    const acquireEntraToken = jest.fn(async () => 'entra-token');
    await expect(getKoreNetApiBearer({
      bearer: 'configured-token',
      jwtSecret: 'secret',
      acquireEntraToken,
    })).resolves.toBe('configured-token');
    expect(acquireEntraToken).not.toHaveBeenCalled();
  });

  it('mints a short-lived API-compatible HS256 token from the mounted secret', async () => {
    const token = mintKoreNetJwt('test-secret', 'korenet.cloud', 'api.korenet.cloud', 'control-plane', 1000);
    const [header, payload] = token.split('.').slice(0, 2).map((part) =>
      JSON.parse(Buffer.from(part, 'base64url').toString('utf8')),
    );
    expect(header).toEqual({ alg: 'HS256', typ: 'JWT' });
    expect(payload).toEqual(expect.objectContaining({
      sub: 'control-plane',
      iss: 'korenet.cloud',
      aud: 'api.korenet.cloud',
      role: 'observer',
      iat: 1000,
      exp: 1300,
    }));
  });

  it('falls back to Workload Identity only when no internal credential is configured', async () => {
    await expect(getKoreNetApiBearer({
      acquireEntraToken: async () => 'entra-token',
    })).resolves.toBe('entra-token');
  });
});