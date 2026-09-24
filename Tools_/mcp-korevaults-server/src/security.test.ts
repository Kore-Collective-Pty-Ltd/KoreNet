import { createBearerTokenProvider, type TokenCredential } from './security';

describe('createBearerTokenProvider', () => {
  it('acquires, caches, and refreshes Workload Identity tokens', async () => {
    let currentTime = 1_000_000;
    let calls = 0;
    const credential: TokenCredential = {
      getToken: async () => {
        calls += 1;
        return {
          token: `token-${calls}`,
          expiresOnTimestamp: currentTime + 180_000,
        };
      },
    };
    const getBearerToken = createBearerTokenProvider(
      credential,
      'api://korenet-production/.default',
      () => currentTime,
    );

    await expect(getBearerToken()).resolves.toBe('token-1');
    await expect(getBearerToken()).resolves.toBe('token-1');
    expect(calls).toBe(1);

    currentTime += 120_001;
    await expect(getBearerToken()).resolves.toBe('token-2');
    expect(calls).toBe(2);
  });

  it('fails closed when Workload Identity returns no token', async () => {
    const credential: TokenCredential = { getToken: async () => null };
    const getBearerToken = createBearerTokenProvider(
      credential,
      'api://korenet-production/.default',
    );

    await expect(getBearerToken()).rejects.toThrow(
      'Failed to acquire Workload Identity token',
    );
  });
});