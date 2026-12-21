type AccessToken = { token: string; expiresOnTimestamp: number };
type TokenCredential = {
  getToken(scope: string, options?: { abortSignal?: AbortSignal }): Promise<AccessToken | null>;
};

type BackendClientOptions = {
  apiBase: string;
  scope: string;
  credential: TokenCredential;
  timeoutMs: number;
  explicitToken?: string;
  fetch?: typeof fetch;
  now?: () => number;
};

export function createBackendGet(options: BackendClientOptions):
  (path: string, correlationId: string) => Promise<{ status: number; body: unknown }> {
  const request = options.fetch ?? fetch;
  const now = options.now ?? Date.now;
  const explicitToken = options.explicitToken?.trim();
  let cachedToken: AccessToken | undefined;

  async function getBearerToken(signal: AbortSignal): Promise<string> {
    if (explicitToken) return explicitToken;
    if (cachedToken && cachedToken.expiresOnTimestamp - 60_000 > now()) return cachedToken.token;
    const scope = options.scope.trim();
    if (!scope) throw new Error('KORENET_API_SCOPE is required for backend authentication');
    const token = await options.credential.getToken(scope, { abortSignal: signal });
    if (!token?.token.trim() || !Number.isFinite(token.expiresOnTimestamp) || token.expiresOnTimestamp <= now()) {
      throw new Error('Failed to acquire a valid Workload Identity token for backend authentication');
    }
    cachedToken = token;
    return token.token;
  }

  return async (path, correlationId) => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), options.timeoutMs);
    try {
      const token = await getBearerToken(controller.signal);
      const response = await request(`${options.apiBase}${path}`, {
        method: 'GET',
        redirect: 'error',
        headers: {
          Accept: 'application/json',
          'x-correlation-id': correlationId,
          Authorization: `Bearer ${token}`,
        },
        signal: controller.signal,
      });
      const text = await response.text();
      let body: unknown = text;
      try { body = text ? JSON.parse(text) : null; } catch { body = text; }
      if (response.status >= 400) throw new Error(`GET ${path} -> HTTP ${response.status}${typeof body === 'string' ? `: ${body.slice(0, 300)}` : ''}`);
      return { status: response.status, body };
    } finally {
      clearTimeout(timer);
    }
  };
}