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
): () => Promise<string> {
  let cachedAccessToken: { token: string; refreshAfter: number } | undefined;

  return async () => {
    const currentTime = now();
    if (cachedAccessToken && cachedAccessToken.refreshAfter > currentTime) {
      return cachedAccessToken.token;
    }

    const accessToken = await credential.getToken(scope);
    if (!accessToken?.token) {
      throw new Error(`Failed to acquire Workload Identity token for ${scope}`);
    }

    cachedAccessToken = {
      token: accessToken.token,
      refreshAfter: Math.max(
        currentTime,
        (accessToken.expiresOnTimestamp ?? currentTime + 300_000) - 60_000,
      ),
    };
    return accessToken.token;
  };
}