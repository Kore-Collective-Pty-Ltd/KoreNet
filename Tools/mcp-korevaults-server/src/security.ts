type AccessToken = {
  token: string;
  expiresOnTimestamp?: number;
};

export type TokenCredential = {
  getToken(scope: string): Promise<AccessToken | null>;
};

export function createBearerTokenProvider(
  credential: TokenCredential,
  scope: string,
  now: () => number = Date.now,
): (() => Promise<string>) & { invalidate(rejected: string): void } {
  let cachedAccessToken: { token: string; refreshAfter: number } | undefined;

  const acquire = async () => {
    const currentTime = now();
    if (cachedAccessToken && cachedAccessToken.refreshAfter > currentTime) {
      return cachedAccessToken.token;
    }

    const accessToken = await credential.getToken(scope);
    const receivedAt = now();
    // Never invent expiry metadata or use a stale/blank bearer. Time can
    // advance while the SDK is acquiring or refreshing the token.
    const expiresAt = accessToken?.expiresOnTimestamp;
    if (!accessToken || typeof accessToken.token !== 'string'
      || !/^\S+$/.test(accessToken.token)
      || typeof expiresAt !== 'number' || !Number.isFinite(expiresAt)
      || expiresAt <= receivedAt) {
      cachedAccessToken = undefined;
      throw new Error('Failed to acquire Workload Identity token with valid expiry');
    }

    cachedAccessToken = {
      token: accessToken.token,
      refreshAfter: Math.max(receivedAt, expiresAt - 60_000),
    };
    return accessToken.token;
  };

  return Object.assign(acquire, {
    invalidate(rejected: string): void {
      // A late 401 must not evict a newer token acquired by another request.
      if (cachedAccessToken?.token === rejected) cachedAccessToken = undefined;
    },
  });
}
