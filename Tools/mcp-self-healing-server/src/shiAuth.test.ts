import type { AccessToken, TokenCredential } from '@azure/core-auth';
import { getShiBearerToken, hasShiAuthConfiguration } from './shiAuth';

class FakeCredential implements TokenCredential {
  public scopes: string[] = [];

  constructor(private readonly accessToken: AccessToken | null) {}

  async getToken(scopes: string | string[]): Promise<AccessToken | null> {
    this.scopes.push(...(Array.isArray(scopes) ? scopes : [scopes]));
    return this.accessToken;
  }
}

describe('hasShiAuthConfiguration', () => {
  it.each([{}, { bearer: '' }, { entraScope: '' }, { bearer: '  ', entraScope: '\t' }])(
    'rejects absent or blank authentication configuration: %j',
    options => expect(hasShiAuthConfiguration(options)).toBe(false),
  );

  it.each([{ bearer: ' issued-token ' }, { entraScope: ' api://shi/.default ' }])(
    'recognizes an explicit authentication source without claiming token validity: %j',
    options => expect(hasShiAuthConfiguration(options)).toBe(true),
  );
});

describe('getShiBearerToken', () => {
  it('uses an explicit issuer-provided bearer without calling Workload Identity', async () => {
    const credential = new FakeCredential(null);

    await expect(getShiBearerToken({ bearer: ' signed-rs256-token ', credential })).resolves.toBe(
      'signed-rs256-token',
    );
    expect(credential.scopes).toEqual([]);
  });

  it('uses Workload Identity only when an explicit trusted scope is configured', async () => {
    const credential = new FakeCredential({ token: 'entra-token', expiresOnTimestamp: Date.now() + 60_000 });

    await expect(
      getShiBearerToken({ entraScope: 'api://shi/.default', credential }),
    ).resolves.toBe('entra-token');
    expect(credential.scopes).toEqual(['api://shi/.default']);
  });

  it('fails closed instead of minting an HS256 token from the shared secret', async () => {
    const credential = new FakeCredential(null);

    await expect(getShiBearerToken({ credential })).rejects.toThrow(
      'SHI authentication is not configured',
    );
  });

  it('fails closed when Workload Identity returns no token', async () => {
    const credential = new FakeCredential(null);

    await expect(
      getShiBearerToken({ entraScope: 'api://shi/.default', credential }),
    ).rejects.toThrow('Workload Identity returned no token');
  });
});