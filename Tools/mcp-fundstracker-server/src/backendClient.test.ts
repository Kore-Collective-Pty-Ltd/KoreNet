import { createBackendGet } from './backendClient';

describe('funds-tracker backend authentication', () => {
  let currentTime: number;
  let getToken: jest.Mock;
  let request: jest.Mock;

  beforeEach(() => {
    currentTime = 1_000_000;
    getToken = jest.fn(async () => ({ token: 'test-identity-token', expiresOnTimestamp: currentTime + 180_000 }));
    request = jest.fn(async () => new Response('{"status":"test-only"}', { status: 200 }));
  });

  function client(overrides: Partial<Parameters<typeof createBackendGet>[0]> = {}) {
    return createBackendGet({
      apiBase: 'https://backend.example.test',
      scope: 'api://test-backend/.default',
      credential: { getToken },
      timeoutMs: 1000,
      fetch: request,
      now: () => currentTime,
      ...overrides,
    });
  }

  it('uses Workload Identity when no explicit bearer is configured', async () => {
    await expect(client()('/vaults/test/nostro/status', 'test-correlation')).resolves.toEqual({
      status: 200, body: { status: 'test-only' },
    });
    expect(getToken).toHaveBeenCalledWith('api://test-backend/.default', { abortSignal: expect.any(AbortSignal) });
    expect(request).toHaveBeenCalledWith('https://backend.example.test/vaults/test/nostro/status', expect.objectContaining({
      method: 'GET', redirect: 'error',
      headers: { Accept: 'application/json', 'x-correlation-id': 'test-correlation', Authorization: 'Bearer test-identity-token' },
    }));
  });

  it('preserves explicit bearer precedence without acquiring another token', async () => {
    await client({ explicitToken: ' test-explicit-token ' })('/vaults/test', 'test-correlation');
    expect(getToken).not.toHaveBeenCalled();
    expect(request.mock.calls[0][1].headers.Authorization).toBe('Bearer test-explicit-token');
  });

  it('caches valid tokens and refreshes before expiry', async () => {
    const read = client();
    await read('/vaults/test', 'first');
    await read('/vaults/test', 'second');
    expect(getToken).toHaveBeenCalledTimes(1);
    currentTime += 120_001;
    await read('/vaults/test', 'third');
    expect(getToken).toHaveBeenCalledTimes(2);
  });

  it.each([
    null,
    { token: '', expiresOnTimestamp: 2_000_000 },
    { token: ' ', expiresOnTimestamp: 2_000_000 },
    { token: 'test-expired', expiresOnTimestamp: 999_999 },
    { token: 'test-invalid-expiry', expiresOnTimestamp: Number.NaN },
  ])('does not send an unauthenticated GET for invalid credential result %p', async (token) => {
    getToken.mockResolvedValue(token);
    await expect(client()('/vaults/test', 'test-correlation')).rejects.toThrow('Failed to acquire a valid Workload Identity token');
    expect(request).not.toHaveBeenCalled();
  });

  it('propagates credential acquisition failure without a backend request', async () => {
    getToken.mockRejectedValue(new Error('test credential unavailable'));
    await expect(client()('/vaults/test', 'test-correlation')).rejects.toThrow('test credential unavailable');
    expect(request).not.toHaveBeenCalled();
  });

  it('fails closed for an empty token scope', async () => {
    await expect(client({ scope: ' ' })('/vaults/test', 'test-correlation')).rejects.toThrow('KORENET_API_SCOPE');
    expect(getToken).not.toHaveBeenCalled();
    expect(request).not.toHaveBeenCalled();
  });

  it('propagates HTTP authorization failures without retry or credential downgrade', async () => {
    request.mockResolvedValue(new Response('{"error":"unauthorized"}', { status: 401 }));
    await expect(client()('/vaults/test', 'test-correlation')).rejects.toThrow('HTTP 401');
    expect(request).toHaveBeenCalledTimes(1);
    expect(getToken).toHaveBeenCalledTimes(1);
  });

  it('aborts token acquisition when the request deadline expires', async () => {
    getToken.mockImplementation((_scope: string, options: { abortSignal: AbortSignal }) => new Promise((_resolve, reject) => {
      options.abortSignal.addEventListener('abort', () => reject(new Error('test credential aborted')), { once: true });
    }));
    await expect(client({ timeoutMs: 5 })('/vaults/test', 'test-correlation')).rejects.toThrow('test credential aborted');
    expect(request).not.toHaveBeenCalled();
  });
});