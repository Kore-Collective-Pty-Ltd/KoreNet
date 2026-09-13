import type { Request, Response } from 'express';

const mockGetToken = jest.fn();
const mockSendMessages = jest.fn();
const mockClose = jest.fn().mockResolvedValue(undefined);
const mockApp = { get: jest.fn(), listen: jest.fn() };
const mockTool = jest.fn();

jest.mock('@azure/identity', () => ({
  DefaultAzureCredential: jest.fn(() => ({ getToken: mockGetToken })),
}));
jest.mock('@azure/service-bus', () => ({
  ServiceBusClient: jest.fn(() => ({
    createSender: () => ({ sendMessages: mockSendMessages, close: mockClose }),
  })),
}));
jest.mock('express', () => jest.fn(() => mockApp));
jest.mock('@modelcontextprotocol/sdk/server/mcp.js', () => ({ McpServer: jest.fn(() => ({ tool: mockTool })) }));
jest.mock('@modelcontextprotocol/sdk/server/stdio.js', () => ({ StdioServerTransport: jest.fn() }));
jest.mock('@modelcontextprotocol/sdk/server/streamableHttp.js', () => ({ StreamableHTTPServerTransport: jest.fn() }));

type Handler = (request: Request, response: Response) => unknown;

describe('control-plane readiness', () => {
  const originalEnv = { ...process.env };
  const originalFetch = global.fetch;
  let mockFetch: jest.Mock;
  let logSpy: jest.SpyInstance;

  function loadRoutes(): void {
    jest.isolateModules(() => { require('./index'); });
  }

  function loadStatusTool(): (input: { correlationId: string }) => Promise<unknown> {
    jest.isolateModules(() => {
      const serverModule = jest.requireActual<typeof import('./index')>('./index');
      serverModule.createMcpServer();
    });
    const registration = mockTool.mock.calls.find(([name]: [string]) => name === 'controlPlane_getStatus');
    if (!registration) throw new Error('Missing status tool');
    return registration[3];
  }

  function invoke(path: string) {
    const registration = mockApp.get.mock.calls.find(([paths]: [string | string[]]) =>
      Array.isArray(paths) ? paths.includes(path) : paths === path,
    );
    if (!registration) throw new Error(`Missing route ${path}`);
    const response = { status: jest.fn().mockReturnThis(), json: jest.fn().mockReturnThis() };
    const completion = Promise.resolve((registration[1] as Handler)({} as Request, response as unknown as Response));
    return { response, completion };
  }

  beforeEach(() => {
    jest.useFakeTimers();
    jest.clearAllMocks();
    process.env['KORENET_API_BASE_URL'] = 'https://monitoring.invalid';
    process.env['KORENET_API_SCOPE'] = 'api://monitoring-test/.default';
    delete process.env['SERVICE_BUS_NAMESPACE_FQDN'];
    mockGetToken.mockReset().mockResolvedValue({ token: 'test-only-token' });
    mockSendMessages.mockReset().mockResolvedValue(undefined);
    mockFetch = jest.fn().mockResolvedValue({ ok: true, text: async () => '{"isRunning":true}' });
    global.fetch = mockFetch;
    logSpy = jest.spyOn(process.stdout, 'write').mockImplementation(() => true);
  });

  afterEach(() => {
    global.fetch = originalFetch;
    process.env = { ...originalEnv };
    logSpy.mockRestore();
    jest.useRealTimers();
  });

  it('requires a completed authenticated read of the existing status API', async () => {
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(200);
    const body = response.json.mock.calls[0][0];
    expect(body).toEqual({ status: 'ready', service: 'mcp-control-plane-server', correlationId: expect.any(String) });
    expect(mockGetToken).toHaveBeenCalledWith('api://monitoring-test/.default', { abortSignal: expect.any(AbortSignal) });
    expect(mockFetch).toHaveBeenCalledTimes(1);
    expect(mockFetch).toHaveBeenCalledWith('https://monitoring.invalid/api/Watchdog/status', {
      method: 'GET',
      headers: { Authorization: 'Bearer test-only-token', 'x-correlation-id': body.correlationId, Accept: 'application/json' },
      signal: expect.any(AbortSignal),
      redirect: 'error',
    });
    expect(jest.getTimerCount()).toBe(0);
    expect(mockApp.listen).not.toHaveBeenCalled();
  });

  it('fails closed without a configured URL', async () => {
    delete process.env['KORENET_API_BASE_URL'];
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(503);
    expect(mockGetToken).not.toHaveBeenCalled();
    expect(mockFetch).not.toHaveBeenCalled();
  });

  it.each([401, 403, 500, 503])('rejects backend HTTP %s without exposing response details', async (status) => {
    mockFetch.mockResolvedValue({ ok: false, status, text: async () => 'private-backend-detail' });
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(503);
    expect(JSON.stringify(response.json.mock.calls)).not.toContain('private-backend-detail');
    expect(JSON.stringify(logSpy.mock.calls)).not.toContain('private-backend-detail');
    expect(logSpy).toHaveBeenCalledWith(expect.stringContaining('CONTROL_PLANE_READINESS_FAILED'));
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each([
    'http://monitoring.invalid',
    'https://user:private-url-secret@monitoring.invalid',
    'https://user@monitoring.invalid',
    'https://@monitoring.invalid',
    'https://monitoring.invalid?token=private-url-secret',
    'https://monitoring.invalid?',
    'https://monitoring.invalid#private-url-secret',
    'https://monitoring.invalid#',
    ' https://monitoring.invalid',
    'https://monitoring.invalid\n',
    'https:\\monitoring.invalid',
    'not-a-url',
  ])('rejects unsafe backend configuration before credentials: %j', async (url) => {
    process.env['KORENET_API_BASE_URL'] = url;
    const statusTool = loadStatusTool();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(503);
    const result = await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    expect(result).toEqual(expect.objectContaining({ isError: true }));
    expect(mockGetToken).not.toHaveBeenCalled();
    expect(mockFetch).not.toHaveBeenCalled();
    expect(JSON.stringify(logSpy.mock.calls)).not.toContain('private-url-secret');
    expect(JSON.stringify(result)).not.toContain('private-url-secret');
  });

  it.each(['https://monitoring.invalid/', 'https://monitoring.invalid/prefix/'])('preserves base paths without duplicate slashes: %s', async (url) => {
    process.env['KORENET_API_BASE_URL'] = url;
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(200);
    expect(mockFetch.mock.calls[0][0]).toBe(url.slice(0, -1) + '/api/Watchdog/status');
  });

  it('rejects redirects for ordinary MCP backend reads as well as readiness', async () => {
    const statusTool = loadStatusTool();
    await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    expect(mockFetch).toHaveBeenCalledTimes(1);
    expect(mockFetch.mock.calls[0][1]).toEqual(expect.objectContaining({ method: 'GET', redirect: 'error' }));
  });

  it.each(['', 'Healthy', '<html>Login</html>', 'null', '{}', '[]'])('rejects invalid status payload %j', async (text) => {
    mockFetch.mockResolvedValue({ ok: true, text: async () => text });
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(503);
  });

  it.each(['token rejection', 'missing token', 'connectivity'])('fails closed on %s', async (failure) => {
    if (failure === 'token rejection') mockGetToken.mockRejectedValue(new Error('private-auth-detail'));
    if (failure === 'missing token') mockGetToken.mockResolvedValue(null);
    if (failure === 'connectivity') mockFetch.mockRejectedValue(new Error('private-network-detail'));
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(503);
    if (failure !== 'connectivity') expect(mockFetch).not.toHaveBeenCalled();
    expect(JSON.stringify(logSpy.mock.calls)).not.toContain('private-');
  });

  it.each(['token', 'fetch', 'body'])('bounds a hanging %s operation and aborts it', async (stage) => {
    const pending = new Promise<never>(() => undefined);
    if (stage === 'token') mockGetToken.mockReturnValue(pending);
    if (stage === 'fetch') mockFetch.mockReturnValue(pending);
    if (stage === 'body') mockFetch.mockResolvedValue({ ok: true, text: () => pending });
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await jest.advanceTimersByTimeAsync(7999);
    expect(response.status).not.toHaveBeenCalled();
    await jest.advanceTimersByTimeAsync(1);
    await completion;
    expect(response.status).toHaveBeenCalledWith(503);
    expect(mockGetToken.mock.calls[0][1].abortSignal.aborted).toBe(true);
    if (stage !== 'token') expect(mockFetch.mock.calls[0][1].signal.aborted).toBe(true);
    expect(jest.getTimerCount()).toBe(0);
  });

  it('does not issue a late backend request when token acquisition finishes after the deadline', async () => {
    let resolveToken!: (value: { token: string }) => void;
    mockGetToken.mockReturnValue(new Promise((resolve) => { resolveToken = resolve; }));
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await jest.advanceTimersByTimeAsync(8000);
    await completion;
    resolveToken({ token: 'test-only-token' });
    await jest.advanceTimersByTimeAsync(0);
    expect(response.status).toHaveBeenCalledTimes(1);
    expect(mockFetch).not.toHaveBeenCalled();
  });

  it.each(['/health', '/healthz'])('keeps %s independent of hanging readiness', async (path) => {
    mockGetToken.mockReturnValue(new Promise<never>(() => undefined));
    loadRoutes();
    const readiness = invoke('/readyz');
    const liveness = invoke(path);
    await liveness.completion;
    expect(liveness.response.status).toHaveBeenCalledWith(200);
    expect(mockGetToken).toHaveBeenCalledTimes(1);
    expect(mockFetch).not.toHaveBeenCalled();
    await jest.advanceTimersByTimeAsync(8000);
    await readiness.completion;
  });

  it('routes readiness failures without waiting for a stalled error publisher', async () => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    mockSendMessages.mockReturnValue(new Promise<never>(() => undefined));
    mockGetToken.mockRejectedValue(new Error('private-auth-detail'));
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(503);
    expect(mockSendMessages).toHaveBeenCalledWith(expect.objectContaining({
      correlationId: response.json.mock.calls[0][0].correlationId,
      body: expect.objectContaining({ error: expect.objectContaining({ code: 'CONTROL_PLANE_READINESS_FAILED' }) }),
    }));
    await jest.advanceTimersByTimeAsync(5000);
  });
});