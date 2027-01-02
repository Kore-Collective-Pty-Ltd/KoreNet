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

  it.each([
    { token: 'abc' },
    { token: 'abc', expiresOnTimestamp: 1_000_000 },
    { token: 'abc', expiresOnTimestamp: 999_999 },
    { token: 'abc', expiresOnTimestamp: Number.NaN },
    { token: 'abc', expiresOnTimestamp: Infinity },
    { token: '   ', expiresOnTimestamp: 1_180_000 },
    { token: 'abc\nxyz', expiresOnTimestamp: 1_180_000 },
  ])('rejects invalid bearer or expiry metadata', async (invalid) => {
    const getBearerToken = createBearerTokenProvider(
      { getToken: async () => invalid }, 'api://korenet-api/.default', () => 1_000_000,
    );
    await expect(getBearerToken()).rejects.toThrow('Failed to acquire Workload Identity token');
  });

  it('checks expiration at token receipt, not before SDK acquisition', async () => {
    let time = 1_000_000;
    const getBearerToken = createBearerTokenProvider(
      { getToken: async () => { time += 10_000; return { token: 'late', expiresOnTimestamp: 1_005_000 }; } },
      'api://korenet-api/.default', () => time,
    );
    await expect(getBearerToken()).rejects.toThrow('Failed to acquire Workload Identity token');
  });

  it('does not reuse a cached bearer when refresh returns invalid data', async () => {
    let time = 1_000_000;
    let calls = 0;
    const getBearerToken = createBearerTokenProvider({
      getToken: async () => {
        calls++;
        return calls === 1
          ? { token: 'first', expiresOnTimestamp: 1_180_000 }
          : { token: 'expired', expiresOnTimestamp: 1_100_000 };
      },
    }, 'api://korenet-api/.default', () => time);
    await expect(getBearerToken()).resolves.toBe('first');
    time += 120_001;
    await expect(getBearerToken()).rejects.toThrow('Failed to acquire Workload Identity token');
    await expect(getBearerToken()).rejects.toThrow('Failed to acquire Workload Identity token');
    expect(calls).toBe(3);
  });
});
it('evicts only the rejected cached token without retrying a request', async () => {
  let calls = 0;
  const acquire = createBearerTokenProvider({
    getToken: async () => ({ token: String(++calls), expiresOnTimestamp: 900_000 }),
  }, 'test-scope', () => 100_000);
  const first = await acquire();
  acquire.invalidate(first);
  expect(calls).toBe(1);
  const second = await acquire();
  expect(second).not.toBe(first);
  acquire.invalidate(first);
  expect(await acquire()).toBe(second);
  expect(calls).toBe(2);
});
