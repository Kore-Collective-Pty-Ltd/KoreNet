import type { Request, Response } from 'express';

const mockGetToken = jest.fn();
const mockSendMessages = jest.fn();
const mockClose = jest.fn().mockResolvedValue(undefined);
const mockCreateSender = jest.fn();
const mockApp = { get: jest.fn(), listen: jest.fn() };
const mockTool = jest.fn();

jest.mock('@azure/identity', () => ({
  DefaultAzureCredential: jest.fn(() => ({ getToken: mockGetToken })),
}));
jest.mock('@azure/service-bus', () => ({
  ServiceBusClient: jest.fn(() => ({
    createSender: mockCreateSender,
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

  function loadStatusTool(): (input: { correlationId: string }, extra?: { signal: AbortSignal }) => Promise<unknown> {
    jest.isolateModules(() => {
      const serverModule = jest.requireActual<typeof import('./index')>('./index');
      serverModule.createMcpServer();
    });
    const registration = mockTool.mock.calls.find(([name]: [string]) => name === 'controlPlane_getStatus');
    if (!registration) throw new Error('Missing status tool');
    return (input, extra = { signal: new AbortController().signal }) => registration[3](input, extra);
  }

  function textResponse(text: () => Promise<unknown>) {
    return { ok: true, body: new ReadableStream<Uint8Array>({
      async start(controller) {
        try {
          controller.enqueue(new TextEncoder().encode(String(await text())));
          controller.close();
        } catch (error) {
          controller.error(error);
        }
      },
    }) };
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

  function expectErrorEnvelope(correlationId: string, errorCode: string, message: string): void {
    expect(mockCreateSender).toHaveBeenCalledWith('korenet-infrastructure-errors');
    expect(mockSendMessages).toHaveBeenCalledWith({
      body: {
        correlationId, severity: 'HIGH', source: 'mcp-control-plane-server',
        timestamp: new Date().toISOString(),
        error: { code: errorCode, message, category: 'infrastructure' },
        context: undefined,
      },
      contentType: 'application/json', correlationId,
      applicationProperties: { severity: 'HIGH', source: 'mcp-control-plane-server', errorCode },
    }, { abortSignal: expect.any(AbortSignal) });
  }

  beforeEach(() => {
    jest.useFakeTimers();
    jest.clearAllMocks();
    process.env['KORENET_API_BASE_URL'] = 'https://monitoring.invalid';
    process.env['KORENET_API_SCOPE'] = 'api://monitoring-test/.default';
    delete process.env['SERVICE_BUS_NAMESPACE_FQDN'];
    // korenetGet prefers an explicit bearer or the mounted JWT secret over the
    // Entra fallback; clear ambient env so tests exercise the Entra path.
    delete process.env['KORENET_API_BEARER'];
    delete process.env['KORENET_API_JWT_SECRET'];
    delete process.env['KORENET_JWT_SECRET'];
    mockGetToken.mockReset().mockResolvedValue({ token: 'test-only-token' });
    mockSendMessages.mockReset().mockResolvedValue(undefined);
    mockClose.mockReset().mockResolvedValue(undefined);
    mockCreateSender.mockReset().mockReturnValue({ sendMessages: mockSendMessages, close: mockClose });
    mockFetch = jest.fn().mockImplementation(async () => textResponse(async () => JSON.stringify({
      status: 'healthy', totalServices: 1, healthyServices: 1,
      degradedServices: 0, unhealthyServices: 0, activeAlerts: 0,
      lastCheck: '2026-09-14T00:00:00Z', version: '1.0.0.0',
    })));
    global.fetch = mockFetch;
    logSpy = jest.spyOn(process.stdout, 'write').mockImplementation(() => true);
  });

  afterEach(() => {
    global.fetch = originalFetch;
    process.env = { ...originalEnv };
    logSpy.mockRestore();
    jest.restoreAllMocks();
    jest.useRealTimers();
  });

  it.each([' ', '\t\n'])('routes blank restart proposal rejection through the registered callback: %j', async (reason) => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'test.servicebus.windows.net';
    loadStatusTool();
    const registration = mockTool.mock.calls.find(([name]: [string]) => name === 'controlPlane_proposeRestartRunbook');
    expect(registration).toBeDefined();
    const correlationId = '11111111-1111-4111-8111-111111111111';
    const result = await registration![3]({ serviceId: 'private-service-detail', reason, correlationId });
    await jest.advanceTimersByTimeAsync(0);
    expect(result).toEqual(expect.objectContaining({ isError: true }));
    expect(JSON.stringify(result)).toContain(correlationId);
    expect(JSON.stringify([result, mockSendMessages.mock.calls, logSpy.mock.calls])).not.toContain('private-service-detail');
    expect(mockSendMessages).toHaveBeenCalledWith(expect.objectContaining({
      correlationId,
      body: expect.objectContaining({ error: expect.objectContaining({ code: 'CONTROL_PLANE_RESTART_PROPOSAL_FAILED' }) }),
    }), { abortSignal: expect.any(AbortSignal) });
    expect(mockFetch).not.toHaveBeenCalled();
    expect(jest.getTimerCount()).toBe(0);
  });

  it('preserves local-only proposal provenance through the registered callback', async () => {
    loadStatusTool();
    const registration = mockTool.mock.calls.find(([name]: [string]) => name === 'controlPlane_proposeRestartRunbook');
    expect(registration).toBeDefined();
    const result = await registration![3]({ serviceId: 'unknown-service', reason: ' inspect ', correlationId: '11111111-1111-4111-8111-111111111111' });
    expect(JSON.parse(result.content[0].text)).toEqual(expect.objectContaining({
      registered: false, executed: false, reason: 'inspect',
      status: 'BLOCKED_UNSUPPORTED_SERVICE',
      provenance: expect.objectContaining({ liveRegistrationChecked: false }),
    }));
    expect(mockFetch).not.toHaveBeenCalled();
    expect(mockGetToken).not.toHaveBeenCalled();
  });

  it('requires a credentialed request returning the watchdog status contract', async () => {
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
    const statusTool = loadStatusTool();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(503);
    expect(await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' }))
      .toEqual(expect.objectContaining({ isError: true }));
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

  it.each(['http://api.korenet.svc.cluster.local', 'http://api.korenet.svc.cluster.local:8080'])('accepts cluster-internal http backends: %s', async (url) => {
    process.env['KORENET_API_BASE_URL'] = url;
    const statusTool = loadStatusTool();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(200);
    await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    for (const [target] of mockFetch.mock.calls) {
      expect(target).toBe(url.replace(/\/+$/, '') + '/api/Watchdog/status');
    }
  });

  it.each(['https://monitoring.invalid/', 'https://monitoring.invalid/prefix/', 'https://monitoring.invalid/prefix', 'https://monitoring.invalid/prefix///'])('preserves base paths without duplicate slashes: %s', async (url) => {
    process.env['KORENET_API_BASE_URL'] = url;
    const statusTool = loadStatusTool();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(200);
    await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    expect(mockFetch).toHaveBeenCalledTimes(2);
    for (const [target] of mockFetch.mock.calls) {
      expect(target).toBe(url.replace(/\/+$/, '') + '/api/Watchdog/status');
    }
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each([
    ['https://monitoring.invalid', 'https://monitoring.invalid/.default'],
    ['https://monitoring.invalid/', 'https://monitoring.invalid/.default'],
    ['https://monitoring.invalid/prefix', 'https://monitoring.invalid/prefix/.default'],
    ['https://monitoring.invalid/prefix///', 'https://monitoring.invalid/prefix/.default'],
  ])('normalizes only default scope trailing slashes for %s', async (url, scope) => {
    process.env['KORENET_API_BASE_URL'] = url;
    delete process.env['KORENET_API_SCOPE'];
    const statusTool = loadStatusTool();
    const readiness = invoke('/readyz');
    await readiness.completion;
    expect(readiness.response.status).toHaveBeenCalledWith(200);
    expect(await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' }))
      .not.toHaveProperty('isError');
    expect(mockGetToken).toHaveBeenCalledTimes(2);
    for (const [requestedScope] of mockGetToken.mock.calls) expect(requestedScope).toBe(scope);
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each(['api://monitoring-test/.default', 'https://resource.invalid/path//.default'])(
    'preserves explicit resource scope %s independently of the request URL', async (scope) => {
      process.env['KORENET_API_BASE_URL'] = 'https://monitoring.invalid/prefix///';
      process.env['KORENET_API_SCOPE'] = scope;
      const statusTool = loadStatusTool();
      const readiness = invoke('/readyz');
      await readiness.completion;
      expect(readiness.response.status).toHaveBeenCalledWith(200);
      await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
      expect(mockGetToken).toHaveBeenCalledTimes(2);
      for (const [requestedScope] of mockGetToken.mock.calls) expect(requestedScope).toBe(scope);
    },
  );

  it.each(['', ' ', '\t\n'])('rejects explicit blank scope %j before credentials', async (scope) => {
    process.env['KORENET_API_SCOPE'] = scope;
    const statusTool = loadStatusTool();
    const readiness = invoke('/readyz');
    await readiness.completion;
    expect(readiness.response.status).toHaveBeenCalledWith(503);
    expect(await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' }))
      .toEqual(expect.objectContaining({ isError: true }));
    expect(mockGetToken).not.toHaveBeenCalled();
    expect(mockFetch).not.toHaveBeenCalled();
    expect(jest.getTimerCount()).toBe(0);
  });

  it('rejects redirects for ordinary MCP backend reads as well as readiness', async () => {
    const statusTool = loadStatusTool();
    await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    expect(mockFetch).toHaveBeenCalledTimes(1);
    expect(mockFetch.mock.calls[0][1]).toEqual(expect.objectContaining({ method: 'GET', redirect: 'error' }));
  });

  it('redacts ordinary read failures from the response and audit', async () => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    mockFetch.mockResolvedValue({ ok: false, status: 503, text: async () => 'private-backend-detail' });
    const statusTool = loadStatusTool();
    const result = await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    expect(result).toEqual(expect.objectContaining({ isError: true }));
    expect(JSON.stringify(result)).not.toContain('private-backend-detail');
    expect(JSON.stringify(logSpy.mock.calls)).not.toContain('private-backend-detail');
    expect(JSON.stringify(mockSendMessages.mock.calls)).not.toContain('private-backend-detail');
  });

  it.each([301, 302, 303, 307, 308, 401, 403, 500, 503])('C04/C08 rejects HTTP %s without reading the error body', async (status) => {
    const text = jest.fn().mockReturnValue(new Promise<never>(() => undefined));
    mockFetch.mockResolvedValue({ ok: false, status, text });
    const statusTool = loadStatusTool();
    const result = await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    const readiness = invoke('/readyz');
    await readiness.completion;
    expect(result).toEqual(expect.objectContaining({ isError: true }));
    expect(readiness.response.status).toHaveBeenCalledWith(503);
    expect(text).not.toHaveBeenCalled();
    expect(mockFetch).toHaveBeenCalledTimes(2);
    for (const [, options] of mockFetch.mock.calls) expect(options.redirect).toBe('error');
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each(['token', 'missing token', 'fetch', 'body', 'non-Error'])('C08 redacts ordinary %s exceptions and their causes', async (stage) => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    const error = Object.assign(new Error('private-outer-detail'), {
      cause: new Error('private-inner-detail'), code: 'private-code', status: 'private-status',
    });
    if (stage === 'token') mockGetToken.mockRejectedValue(error);
    if (stage === 'missing token') mockGetToken.mockResolvedValue({ token: '' });
    if (stage === 'fetch') mockFetch.mockRejectedValue(error);
    if (stage === 'body') mockFetch.mockImplementation(async () => textResponse(async () => { throw error; }));
    if (stage === 'non-Error') mockFetch.mockRejectedValue('private-non-error');
    const statusTool = loadStatusTool();
    const result = await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    expect(result).toEqual({ isError: true, content: [{ type: 'text', text: expect.any(String) }] });
    const body = JSON.parse((result as { content: { text: string }[] }).content[0]!.text);
    expect(body).toEqual(expect.objectContaining({
      success: false, status: 'ERROR', operation: 'controlPlane.getStatus',
      correlationId: '11111111-1111-4111-8111-111111111111',
      message: 'Monitoring backend unavailable', innerError: null, innerExceptionChain: [],
    }));
    await jest.advanceTimersByTimeAsync(0);
    expect(mockSendMessages).toHaveBeenCalledTimes(1);
    expect(JSON.stringify([result, logSpy.mock.calls, mockSendMessages.mock.calls])).not.toContain('private-');
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each(['token', 'fetch', 'body'])('C06/C07 bounds an ordinary hanging %s operation at 9000ms and aborts it', async (stage) => {
    const pending = new Promise<never>(() => undefined);
    if (stage === 'token') mockGetToken.mockReturnValue(pending);
    if (stage === 'fetch') mockFetch.mockReturnValue(pending);
    if (stage === 'body') mockFetch.mockImplementation(async () => textResponse(() => pending));
    const statusTool = loadStatusTool();
    const settled = jest.fn();
    const completion = statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' }).then(settled);
    await jest.advanceTimersByTimeAsync(8999);
    expect(settled).not.toHaveBeenCalled();
    await jest.advanceTimersByTimeAsync(1);
    await completion;
    expect(settled).toHaveBeenCalledTimes(1);
    expect(settled).toHaveBeenCalledWith(expect.objectContaining({ isError: true }));
    expect(mockGetToken.mock.calls[0][1].abortSignal.aborted).toBe(true);
    if (stage !== 'token') expect(mockFetch.mock.calls[0][1].signal.aborted).toBe(true);
    expect(jest.getTimerCount()).toBe(0);
  });

  it('C07 prevents a late ordinary token from starting a backend request', async () => {
    let resolveToken!: (value: { token: string }) => void;
    mockGetToken.mockReturnValue(new Promise((resolve) => { resolveToken = resolve; }));
    const statusTool = loadStatusTool();
    const completion = statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    await jest.advanceTimersByTimeAsync(9000);
    expect(await completion).toEqual(expect.objectContaining({ isError: true }));
    resolveToken({ token: 'test-only-token' });
    await jest.advanceTimersByTimeAsync(0);
    expect(mockFetch).not.toHaveBeenCalled();
    expect(jest.getTimerCount()).toBe(0);
  });

  it('C07 prevents a late ordinary fetch from reading its body', async () => {
    let resolveFetch!: (value: unknown) => void;
    const text = jest.fn().mockResolvedValue('{}');
    mockFetch.mockReturnValue(new Promise((resolve) => { resolveFetch = resolve; }));
    const statusTool = loadStatusTool();
    const completion = statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    await jest.advanceTimersByTimeAsync(9000);
    expect(await completion).toEqual(expect.objectContaining({ isError: true }));
    resolveFetch({ ok: true, text });
    await jest.advanceTimersByTimeAsync(0);
    expect(text).not.toHaveBeenCalled();
    expect(jest.getTimerCount()).toBe(0);
  });

  it('C07 preserves the 8000ms fetch timeout signal alongside the whole-read deadline', async () => {
    const fetchTimeout = new AbortController();
    const timeoutSpy = jest.spyOn(AbortSignal, 'timeout').mockReturnValue(fetchTimeout.signal);
    mockFetch.mockImplementation((_url: string, options: RequestInit) => new Promise((_resolve, reject) => {
      options.signal!.addEventListener('abort', () => reject(new Error('private-abort-detail')), { once: true });
    }));
    const statusTool = loadStatusTool();
    const completion = statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    await jest.advanceTimersByTimeAsync(0);
    expect(timeoutSpy).toHaveBeenCalledWith(8000);
    fetchTimeout.abort();
    const result = await completion;
    expect(result).toEqual(expect.objectContaining({ isError: true }));
    expect(mockFetch.mock.calls[0][1].signal.aborted).toBe(true);
    expect(JSON.stringify(result)).not.toContain('private-abort-detail');
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each(['sender', 'send throws', 'send rejects', 'close rejects', 'send stalls', 'close stalls'])('C09 contains and redacts audit failure: %s', async (stage) => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    mockGetToken.mockRejectedValue(new Error('private-auth-detail'));
    const error = new Error('private-audit-detail');
    const pending = new Promise<never>(() => undefined);
    if (stage === 'sender') mockCreateSender.mockImplementation(() => { throw error; });
    if (stage === 'send throws') mockSendMessages.mockImplementation(() => { throw error; });
    if (stage === 'send rejects') mockSendMessages.mockRejectedValue(error);
    if (stage === 'close rejects') mockClose.mockRejectedValue(error);
    if (stage === 'send stalls') mockSendMessages.mockReturnValue(pending);
    if (stage === 'close stalls') mockClose.mockReturnValue(pending);
    const statusTool = loadStatusTool();
    const result = await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    const readiness = invoke('/readyz');
    await readiness.completion;
    expect(result).toEqual(expect.objectContaining({ isError: true }));
    expect(readiness.response.status).toHaveBeenCalledWith(503);
    expect(mockCreateSender).toHaveBeenCalledTimes(2);
    await jest.advanceTimersByTimeAsync(5000);
    expect(logSpy).toHaveBeenCalledWith(expect.stringContaining(stage.startsWith('close')
      ? 'Error routing sender cleanup unconfirmed' : 'Error routing publish unconfirmed'));
    expect(mockClose).toHaveBeenCalledTimes(stage === 'sender' ? 0 : 2);
    expect(JSON.stringify([result, readiness.response.json.mock.calls, logSpy.mock.calls, mockSendMessages.mock.calls])).not.toContain('private-');
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each([false, true])('C09 preserves the audit attempt when stdout throws (backend failure: %s)', async (backendFailure) => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    if (backendFailure) mockGetToken.mockRejectedValue(new Error('private-auth-detail'));
    logSpy.mockImplementation(() => { throw new Error('private-logger-detail'); });
    const statusTool = loadStatusTool();
    const result = await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    await jest.advanceTimersByTimeAsync(0);
    expect(result).toEqual(expect.objectContaining({ isError: true }));
    expect(mockSendMessages).toHaveBeenCalledWith(expect.objectContaining({
      correlationId: '11111111-1111-4111-8111-111111111111',
      body: expect.objectContaining({ error: expect.objectContaining({ code: 'CONTROLPLANE_GETSTATUS_FAILED' }) }),
    }), { abortSignal: expect.any(AbortSignal) });
    expect(JSON.stringify([result, mockSendMessages.mock.calls])).not.toContain('private-');
    expect(jest.getTimerCount()).toBe(0);
  });

  it('C09 contains simultaneous logger and publisher exceptions for readiness and ordinary reads', async () => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    mockGetToken.mockRejectedValue(new Error('private-auth-detail'));
    mockSendMessages.mockRejectedValue(new Error('private-audit-detail'));
    logSpy.mockImplementation(() => { throw new Error('private-logger-detail'); });
    const statusTool = loadStatusTool();
    const result = await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    const readiness = invoke('/readyz');
    await readiness.completion;
    await jest.advanceTimersByTimeAsync(0);
    expect(result).toEqual(expect.objectContaining({ isError: true }));
    expect(readiness.response.status).toHaveBeenCalledWith(503);
    expect(mockSendMessages).toHaveBeenCalledTimes(2);
    expect(JSON.stringify([result, readiness.response.json.mock.calls, mockSendMessages.mock.calls])).not.toContain('private-');
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each([
    ['', {}],
    ['Healthy', { status: 'Healthy', raw: 'Healthy' }],
    ['{"isRunning":true}', { isRunning: true }],
  ])('C10 preserves ordinary read success parsing for %j and clears its deadline', async (text, expected) => {
    mockFetch.mockImplementation(async () => textResponse(async () => text));
    const statusTool = loadStatusTool();
    expect(await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' }))
      .toEqual({ content: [{ type: 'text', text: JSON.stringify(expected) }] });
    expect(mockGetToken.mock.calls[0][1].abortSignal.aborted).toBe(false);
    expect(jest.getTimerCount()).toBe(0);
    await jest.advanceTimersByTimeAsync(9000);
    expect(mockSendMessages).not.toHaveBeenCalled();
    expect(logSpy).not.toHaveBeenCalledWith(expect.stringContaining('_FAILED'));
  });

  it.each(['', 'Healthy', '<html>Login</html>', 'null', '{}', '[]'])('rejects invalid status payload %j', async (text) => {
    mockFetch.mockImplementation(async () => textResponse(async () => text));
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(503);
  });

  it.each([
    { isRunning: true },
    { isRunning: false },
    { isRunning: null },
    { isRunning: 'true' },
    { isRunning: 'false' },
    { isRunning: 1 },
    { status: 'healthy' },
    { reachable: true },
    { success: true },
    { error: 'private-backend-detail' },
  ])('rejects HTTP success without the watchdog status contract: %j', async (payload) => {
    mockFetch.mockImplementation(async () => textResponse(async () => JSON.stringify(payload)));
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledTimes(1);
    expect(response.status).toHaveBeenCalledWith(503);
    expect(response.json).toHaveBeenCalledWith({
      status: 'not ready',
      service: 'mcp-control-plane-server',
      reason: 'Monitoring backend unavailable',
      correlationId: expect.any(String),
    });
    expect(logSpy).toHaveBeenCalledWith(expect.stringContaining('CONTROL_PLANE_READINESS_FAILED'));
    expect(JSON.stringify(response.json.mock.calls)).not.toContain('private-backend-detail');
    expect(JSON.stringify(logSpy.mock.calls)).not.toContain('private-backend-detail');
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each(['healthy', 'degraded', 'unhealthy'])('accepts monitoring status %s without requiring all monitored services healthy', async (status) => {
    mockFetch.mockImplementation(async () => textResponse(async () => JSON.stringify({
      status, totalServices: 1, healthyServices: status === 'healthy' ? 1 : 0,
      degradedServices: status === 'degraded' ? 1 : 0,
      unhealthyServices: status === 'unhealthy' ? 1 : 0,
      activeAlerts: status === 'unhealthy' ? 1 : 0,
      lastCheck: '2026-09-14T00:00:00Z', version: '1.0.0.0',
    })));
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(200);
  });

  it.each([
    { totalServices: 0 }, { totalServices: -1 }, { totalServices: 1.5 },
    { healthyServices: -1 }, { activeAlerts: '0' }, { lastCheck: 'invalid' },
    { version: '' }, { status: 'unknown' },
  ])('rejects invalid watchdog fields %j', async (overrides) => {
    mockFetch.mockImplementation(async () => textResponse(async () => JSON.stringify({
      status: 'healthy', totalServices: 1, healthyServices: 1,
      degradedServices: 0, unhealthyServices: 0, activeAlerts: 0,
      lastCheck: '2026-09-14T00:00:00Z', version: '1.0.0.0', ...overrides,
    })));
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(503);
  });

  describe('Wave2 watchdog evidence', () => {
    const validStatus = {
      status: 'healthy', totalServices: 7, healthyServices: 7,
      degradedServices: 0, unhealthyServices: 0, activeAlerts: 0,
      lastCheck: '2026-09-14T00:00:00Z', version: '1.0.0.0',
    };
    const counterFields = ['totalServices', 'healthyServices', 'degradedServices', 'unhealthyServices', 'activeAlerts'] as const;

    async function expectReadiness(payload: unknown, statusCode: number): Promise<void> {
      mockFetch.mockImplementation(async () => textResponse(async () => JSON.stringify(payload)));
      loadRoutes();
      const { response, completion } = invoke('/readyz');
      await completion;
      expect(response.status).toHaveBeenCalledTimes(1);
      expect(response.status).toHaveBeenCalledWith(statusCode);
      expect(jest.getTimerCount()).toBe(0);
    }

    it('W01 accepts the WatchdogStatus source fields without isRunning', async () => {
      await expectReadiness(validStatus, 200);
      expect(mockFetch.mock.calls[0][0]).toBe('https://monitoring.invalid/api/Watchdog/status');
    });

    it.each(counterFields)('W02 rejects unsafe %s even with a safe inventory ceiling', async (field) => {
      await expectReadiness({
        ...validStatus, totalServices: Number.MAX_SAFE_INTEGER, healthyServices: 0,
        [field]: Number.MAX_SAFE_INTEGER + 1,
      }, 503);
    });

    it.each(counterFields.flatMap(field => [-1, 0.5, '1', null, 1e100].map(value => ({ field, value }))))(
      'W02 rejects invalid counter $field=$value', async ({ field, value }) => {
        await expectReadiness({ ...validStatus, [field]: value }, 503);
      },
    );

    it.each(['healthyServices', 'degradedServices', 'unhealthyServices', 'activeAlerts'] as const)(
      'W03 rejects %s exceeding registered inventory', async (field) => {
        await expectReadiness({ ...validStatus, healthyServices: 0, [field]: 8 }, 503);
      },
    );

    it.each([
      { healthyServices: 4, degradedServices: 4, unhealthyServices: 0 },
      { healthyServices: 3, degradedServices: 3, unhealthyServices: 2 },
      { healthyServices: 0, degradedServices: 4, unhealthyServices: 4 },
      { totalServices: Number.MAX_SAFE_INTEGER, healthyServices: Number.MAX_SAFE_INTEGER - 1, degradedServices: 1, unhealthyServices: 1 },
      { totalServices: Number.MAX_SAFE_INTEGER - 1, healthyServices: Number.MAX_SAFE_INTEGER - 1, degradedServices: 1, unhealthyServices: 1 },
    ])('W04 rejects overcounted aggregate %j', async (overrides) => {
      await expectReadiness({ ...validStatus, ...overrides }, 503);
    });

    it.each([
      { healthyServices: 0 },
      { healthyServices: 2, degradedServices: 1, unhealthyServices: 1, activeAlerts: 1 },
      { healthyServices: 3, degradedServices: 2, unhealthyServices: 2, activeAlerts: 2 },
    ])('W04 accepts empty, pending or complete probe inventory %j', async (overrides) => {
      await expectReadiness({ ...validStatus, ...overrides }, 200);
    });

    it('W05 rejects zero registered inventory even when all buckets are zero', async () => {
      await expectReadiness({ ...validStatus, totalServices: 0, healthyServices: 0 }, 503);
    });

    it.each([
      { unhealthyServices: 0, activeAlerts: 1 },
      { unhealthyServices: 2, activeAlerts: 1 },
      { unhealthyServices: 1, activeAlerts: 2 },
    ])('rejects alert counts inconsistent with WatchdogService mapping %j', async (overrides) => {
      await expectReadiness({ ...validStatus, healthyServices: 0, ...overrides }, 503);
      expect(logSpy).toHaveBeenCalledWith(expect.stringContaining('CONTROL_PLANE_READINESS_FAILED'));
    });

    it.each([
      'invalid', '2026-02-30T00:00:00Z', '2026-09-14', '2026-09-14T00:00:00',
      '2026-09-14T25:00:00Z', '2026-09-14T00:60:00Z', '', null,
    ])('W06 rejects malformed or unzoned lastCheck %j', async (lastCheck) => {
      await expectReadiness({ ...validStatus, lastCheck }, 503);
    });

    it.each(['2026-09-14T02:00:00+02:00', '2026-09-13T19:00:00-05:00', '2026-09-14T00:00:00.1234567Z'])(
      'W06 accepts offset or .NET precision timestamp %s', async (lastCheck) => {
        await expectReadiness({ ...validStatus, lastCheck }, 200);
      },
    );

    it.each(['healthy', 'degraded', 'unhealthy'])('W07 accepts %s with pending probe counts', async (status) => {
      await expectReadiness({ ...validStatus, status, healthyServices: 0 }, 200);
    });

    it.each(['Healthy', 'unknown', '', null])('W07 rejects unsupported status %j', async (status) => {
      await expectReadiness({ ...validStatus, status }, 503);
    });

    it.each(Object.keys(validStatus) as (keyof typeof validStatus)[])('W08 rejects missing %s', async (field) => {
      const payload: Partial<typeof validStatus> = { ...validStatus };
      delete payload[field];
      await expectReadiness(payload, 503);
    });

    it.each(['token', 'fetch', 'body'])('W09 ignores late %s completion after readiness timeout', async (stage) => {
      let resolvePending!: (value: unknown) => void;
      const pending = new Promise(resolve => { resolvePending = resolve; });
      const text = jest.fn().mockResolvedValue(JSON.stringify(validStatus));
      if (stage === 'token') mockGetToken.mockReturnValue(pending);
      if (stage === 'fetch') mockFetch.mockReturnValue(pending);
      if (stage === 'body') mockFetch.mockImplementation(async () => textResponse(() => pending));
      loadRoutes();
      const { response, completion } = invoke('/readyz');
      await jest.advanceTimersByTimeAsync(7999);
      expect(response.status).not.toHaveBeenCalled();
      await jest.advanceTimersByTimeAsync(1);
      await completion;
      expect(response.status).toHaveBeenCalledWith(503);
      expect(mockGetToken.mock.calls[0][1].abortSignal.aborted).toBe(true);
      if (stage !== 'token') expect(mockFetch.mock.calls[0][1].signal.aborted).toBe(true);
      resolvePending(stage === 'token' ? { token: 'test-only-token' } : stage === 'fetch' ? { ok: true, text } : JSON.stringify(validStatus));
      await jest.advanceTimersByTimeAsync(0);
      expect(response.status).toHaveBeenCalledTimes(1);
      if (stage === 'token') expect(mockFetch).not.toHaveBeenCalled();
      expect(text).not.toHaveBeenCalled();
      expect(jest.getTimerCount()).toBe(0);
    });

    it.each(['schema', 'json', 'exception'])('W10 redacts readiness %s failures from response, logs and audit', async (stage) => {
      process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
      if (stage === 'schema') mockFetch.mockImplementation(async () => textResponse(async () => JSON.stringify({ ...validStatus, totalServices: 'private-count-detail' })));
      if (stage === 'json') mockFetch.mockImplementation(async () => textResponse(async () => '{private-json-detail'));
      if (stage === 'exception') mockGetToken.mockRejectedValue(Object.assign(new Error('private-auth-detail'), { cause: new Error('private-cause-detail') }));
      loadRoutes();
      const { response, completion } = invoke('/readyz');
      await completion;
      await jest.advanceTimersByTimeAsync(0);
      expect(response.status).toHaveBeenCalledWith(503);
      expect(response.json).toHaveBeenCalledWith({
        status: 'not ready', service: 'mcp-control-plane-server',
        reason: 'Monitoring backend unavailable', correlationId: expect.any(String),
      });
      expect(mockSendMessages).toHaveBeenCalledTimes(1);
      expect(mockSendMessages).toHaveBeenCalledWith(expect.objectContaining({
        correlationId: response.json.mock.calls[0][0].correlationId,
        body: expect.objectContaining({ error: expect.objectContaining({ code: 'CONTROL_PLANE_READINESS_FAILED' }) }),
      }), { abortSignal: expect.any(AbortSignal) });
      expect(JSON.stringify([response.json.mock.calls, logSpy.mock.calls, mockSendMessages.mock.calls])).not.toContain('private-');
      expect(jest.getTimerCount()).toBe(0);
    });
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
    if (stage === 'body') mockFetch.mockImplementation(async () => textResponse(() => pending));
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

  it.each([undefined, '1', '1048577'])('enforces the 1 MiB streaming byte cap with Content-Length %s and cancels overflow', async (contentLength) => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    const cancel = jest.fn();
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new Uint8Array(1024 * 1024));
        controller.enqueue(new Uint8Array(1));
      },
      cancel,
    });
    mockFetch.mockResolvedValue(new globalThis.Response(body, {
      headers: contentLength === undefined ? {} : { 'Content-Length': contentLength },
    }));
    const statusTool = loadStatusTool();
    expect(await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' }))
      .toEqual(expect.objectContaining({ isError: true }));
    await jest.advanceTimersByTimeAsync(0);
    expectErrorEnvelope('11111111-1111-4111-8111-111111111111', 'CONTROLPLANE_GETSTATUS_FAILED', 'controlPlane.getStatus failed: Monitoring backend unavailable');
    expect(mockSendMessages).toHaveBeenCalledTimes(1);
    expect(mockClose).toHaveBeenCalledTimes(1);
    expect(cancel).toHaveBeenCalledTimes(1);
    expect(body.locked).toBe(false);
    expect(jest.getTimerCount()).toBe(0);
  });

  it('accepts a small valid body despite overreported Content-Length for readiness and ordinary reads', async () => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    const payload = {
      status: 'healthy', totalServices: 1, healthyServices: 1,
      degradedServices: 0, unhealthyServices: 0, activeAlerts: 0,
      lastCheck: '2026-09-14T00:00:00Z', version: '1.0.0.0',
    };
    mockFetch.mockImplementation(async () => new globalThis.Response(JSON.stringify(payload), {
      headers: { 'Content-Length': '1048577' },
    }));
    const statusTool = loadStatusTool();
    const readiness = invoke('/readyz');
    await readiness.completion;
    expect(readiness.response.status).toHaveBeenCalledWith(200);
    expect(await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' }))
      .toEqual({ content: [{ type: 'text', text: JSON.stringify(payload) }] });
    expect(mockFetch).toHaveBeenCalledTimes(2);
    expect(mockSendMessages).not.toHaveBeenCalled();
    expect(jest.getTimerCount()).toBe(0);
  });

  it('accepts exactly 1 MiB and decodes UTF-8 split across stream chunks', async () => {
    const bytes = new TextEncoder().encode('"' + '\u20ac' + 'a'.repeat(1024 * 1024 - 5) + '"');
    expect(bytes.byteLength).toBe(1024 * 1024);
    const cancel = jest.fn();
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(bytes.subarray(0, 2));
        controller.enqueue(bytes.subarray(2));
        controller.close();
      },
      cancel,
    });
    mockFetch.mockResolvedValue(new globalThis.Response(body));
    const statusTool = loadStatusTool();
    expect(await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' }))
      .toEqual({ content: [{ type: 'text', text: new TextDecoder().decode(bytes) }] });
    expect(cancel).not.toHaveBeenCalled();
    expect(body.locked).toBe(false);
    expect(jest.getTimerCount()).toBe(0);
  });

  it('rejects UTF-8 bytes exceeding 1 MiB even when character count is smaller', async () => {
    const cancel = jest.fn();
    const text = '\u20ac'.repeat(350000);
    expect(text.length).toBeLessThan(1024 * 1024);
    mockFetch.mockResolvedValue(new globalThis.Response(new ReadableStream<Uint8Array>({
      start(controller) { controller.enqueue(new TextEncoder().encode(text)); },
      cancel,
    })));
    const statusTool = loadStatusTool();
    expect(await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' }))
      .toEqual(expect.objectContaining({ isError: true }));
    expect(cancel).toHaveBeenCalledTimes(1);
  });

  it('bounds readiness at 1 MiB without Content-Length even when JSON is otherwise valid', async () => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    const payload = JSON.stringify({
      status: 'healthy', totalServices: 1, healthyServices: 1,
      degradedServices: 0, unhealthyServices: 0, activeAlerts: 0,
      lastCheck: '2026-09-14T00:00:00Z', version: '1.0.0.0',
    });
    const cancel = jest.fn();
    mockFetch.mockResolvedValue(new globalThis.Response(new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new TextEncoder().encode(payload));
        controller.enqueue(new TextEncoder().encode(' '.repeat(1024 * 1024 + 1 - payload.length)));
      },
      cancel,
    })));
    loadRoutes();
    const { response, completion } = invoke('/readyz');
    await completion;
    expect(response.status).toHaveBeenCalledWith(503);
    await jest.advanceTimersByTimeAsync(0);
    expectErrorEnvelope(response.json.mock.calls[0][0].correlationId, 'CONTROL_PLANE_READINESS_FAILED', 'Monitoring backend unavailable');
    expect(mockSendMessages).toHaveBeenCalledTimes(1);
    expect(cancel).toHaveBeenCalledTimes(1);
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each(['stalls', 'rejects'])('overflow returns promptly when reader cancellation %s', async (failure) => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    const cancel = jest.fn(() => failure === 'stalls'
      ? new Promise<never>(() => undefined)
      : Promise.reject(new Error('private-cancel-detail')));
    const body = new ReadableStream<Uint8Array>({
      start(controller) { controller.enqueue(new TextEncoder().encode('private-body-detail' + 'a'.repeat(1024 * 1024))); },
      cancel,
    });
    mockFetch.mockResolvedValue(new globalThis.Response(body));
    const statusTool = loadStatusTool();
    const result = await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' });
    await jest.advanceTimersByTimeAsync(0);
    expect(result).toEqual(expect.objectContaining({ isError: true }));
    expect(cancel).toHaveBeenCalledTimes(1);
    expect(body.locked).toBe(false);
    expect(JSON.stringify([result, logSpy.mock.calls, mockSendMessages.mock.calls])).not.toContain('private-');
    expectErrorEnvelope('11111111-1111-4111-8111-111111111111', 'CONTROLPLANE_GETSTATUS_FAILED', 'controlPlane.getStatus failed: Monitoring backend unavailable');
    if (failure === 'rejects') {
      expect(logSpy).toHaveBeenCalledWith(expect.stringContaining('RESPONSE_CANCEL_FAILED'));
      expectErrorEnvelope('11111111-1111-4111-8111-111111111111', 'RESPONSE_CANCEL_FAILED', 'Backend response cancellation failed');
    }
    expect(mockSendMessages).toHaveBeenCalledTimes(failure === 'rejects' ? 2 : 1);
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each([
    'getStatus', 'listServices', 'getMetrics', 'checkServiceHealth', 'checkAllServiceHealth',
    'getActiveAlerts', 'getIncidentHistory', 'getRecoveryActions', 'getSystemHealth',
    'getSystemServices', 'getSystemMetricsSnapshot',
  ])('SDK extra.signal pre-cancellation prevents credentials for %s', async (name) => {
    loadStatusTool();
    const callback = mockTool.mock.calls.find(([toolName]: [string]) => toolName === `controlPlane_${name}`)?.[3];
    expect(callback).toEqual(expect.any(Function));
    const result = await callback({
      correlationId: '11111111-1111-4111-8111-111111111111', serviceId: 'test-service', limit: 50,
    }, { signal: AbortSignal.abort(new Error('private-caller-detail')) });
    expect(result).toEqual(expect.objectContaining({ isError: true }));
    expect(mockGetToken).not.toHaveBeenCalled();
    expect(mockFetch).not.toHaveBeenCalled();
    expect(JSON.stringify([result, logSpy.mock.calls])).not.toContain('private-caller-detail');
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each(['readiness', 'tool'])('disposes rejected streams without reading or awaiting cancellation for %s', async (target) => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    const cancel = jest.fn(() => new Promise<never>(() => undefined));
    const pull = jest.fn();
    const body = new ReadableStream<Uint8Array>({ pull, cancel }, { highWaterMark: 0 });
    mockFetch.mockResolvedValue(new globalThis.Response(body, { status: 503 }));
    const statusTool = loadStatusTool();
    const startedAt = Date.now();
    if (target === 'tool') {
      expect(await statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' }))
        .toEqual(expect.objectContaining({ isError: true }));
    } else {
      const readiness = invoke('/readyz');
      await readiness.completion;
      expect(readiness.response.status).toHaveBeenCalledWith(503);
    }
    await jest.advanceTimersByTimeAsync(0);
    expect(Date.now()).toBe(startedAt);
    expect(cancel).toHaveBeenCalledTimes(1);
    expect(pull).not.toHaveBeenCalled();
    expect(body.locked).toBe(false);
    expect(mockSendMessages).toHaveBeenCalledTimes(1);
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each(['throws', 'rejects'])('audits sanitized rejected-stream cancellation that %s', async (failure) => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    const cancel = jest.fn(() => {
      const error = new Error('private-cancel-detail');
      if (failure === 'throws') throw error;
      return Promise.reject(error);
    });
    const pull = jest.fn();
    const body = new ReadableStream<Uint8Array>({ pull, cancel }, { highWaterMark: 0 });
    mockFetch.mockResolvedValue(new globalThis.Response(body, { status: 401 }));
    const statusTool = loadStatusTool();
    const correlationId = '11111111-1111-4111-8111-111111111111';
    const result = await statusTool({ correlationId });
    await jest.advanceTimersByTimeAsync(0);
    expect(result).toEqual(expect.objectContaining({ isError: true }));
    expect(cancel).toHaveBeenCalledTimes(1);
    expect(pull).not.toHaveBeenCalled();
    expect(body.locked).toBe(false);
    expectErrorEnvelope(correlationId, 'RESPONSE_CANCEL_FAILED', 'Backend response cancellation failed');
    expect(mockSendMessages).toHaveBeenCalledTimes(2);
    expect(JSON.stringify([result, logSpy.mock.calls, mockSendMessages.mock.calls])).not.toContain('private-');
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each(['readiness', 'tool', 'fetch timeout', 'caller'].flatMap(target =>
    ['resolves', 'throws', 'rejects', 'stalls'].map(cancellation => ({ target, cancellation })),
  ))('disposes late fetch streams after $target with cancellation that $cancellation', async ({ target, cancellation }) => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    const fetchTimeout = new AbortController();
    jest.spyOn(AbortSignal, 'timeout').mockReturnValue(fetchTimeout.signal);
    let resolveFetch!: (value: globalThis.Response) => void;
    mockFetch.mockReturnValue(new Promise<globalThis.Response>(resolve => { resolveFetch = resolve; }));
    const cancel = jest.fn(() => {
      if (cancellation === 'throws') throw new Error('private-cancel-detail');
      if (cancellation === 'rejects') return Promise.reject(new Error('private-cancel-detail'));
      if (cancellation === 'stalls') return new Promise<never>(() => undefined);
      return Promise.resolve();
    });
    const pull = jest.fn();
    const body = new ReadableStream<Uint8Array>({ pull, cancel }, { highWaterMark: 0 });
    const statusTool = loadStatusTool();
    const caller = new AbortController();
    const readiness = target === 'readiness' ? invoke('/readyz') : undefined;
    const settled = jest.fn();
    const correlationId = '11111111-1111-4111-8111-111111111111';
    const completion = (readiness?.completion ?? statusTool({ correlationId }, { signal: caller.signal })).then(settled);
    await jest.advanceTimersByTimeAsync(target === 'readiness' ? 8000 : target === 'tool' ? 9000 : 0);
    if (target === 'caller') caller.abort(new Error('private-caller-detail'));
    if (target === 'fetch timeout') fetchTimeout.abort();
    else await completion;
    resolveFetch(new globalThis.Response(body));
    await completion;
    await jest.advanceTimersByTimeAsync(0);
    expect(settled).toHaveBeenCalledTimes(1);
    if (readiness) expect(readiness.response.status).toHaveBeenCalledWith(503);
    else expect(settled).toHaveBeenCalledWith(expect.objectContaining({ isError: true }));
    expect(cancel).toHaveBeenCalledTimes(1);
    expect(pull).not.toHaveBeenCalled();
    expect(body.locked).toBe(false);
    const cancellationFailed = cancellation === 'throws' || cancellation === 'rejects';
    if (cancellationFailed) expectErrorEnvelope(readiness?.response.json.mock.calls[0][0].correlationId ?? correlationId,
      'RESPONSE_CANCEL_FAILED', 'Backend response cancellation failed');
    expect(mockSendMessages).toHaveBeenCalledTimes(cancellationFailed ? 2 : 1);
    expect(JSON.stringify([settled.mock.calls, readiness?.response.json.mock.calls, logSpy.mock.calls, mockSendMessages.mock.calls])).not.toContain('private-');
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each(['readiness', 'tool', 'fetch timeout', 'caller'].flatMap(target =>
    ['resolves', 'rejects', 'stalls'].map(outcome => ({ target, outcome })),
  ))('releases pending stream reads after $target even when pull and cancellation $outcome', async ({ target, outcome }) => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    const fetchTimeout = new AbortController();
    jest.spyOn(AbortSignal, 'timeout').mockReturnValue(fetchTimeout.signal);
    let resolvePull!: () => void;
    let rejectPull!: (error: Error) => void;
    const pull = jest.fn(() => new Promise<void>((resolve, reject) => { resolvePull = resolve; rejectPull = reject; }));
    const cancel = jest.fn(() => outcome === 'stalls' ? new Promise<never>(() => undefined)
      : outcome === 'rejects' ? Promise.reject(new Error('private-cancel-detail')) : Promise.resolve());
    const body = new ReadableStream<Uint8Array>({ pull, cancel }, { highWaterMark: 0 });
    mockFetch.mockResolvedValue(new globalThis.Response(body));
    const statusTool = loadStatusTool();
    const caller = new AbortController();
    const correlationId = '11111111-1111-4111-8111-111111111111';
    const readiness = target === 'readiness' ? invoke('/readyz') : undefined;
    const settled = jest.fn();
    const completion = (readiness?.completion ?? statusTool({ correlationId }, { signal: caller.signal })).then(settled);
    await jest.advanceTimersByTimeAsync(0);
    expect(pull).toHaveBeenCalledTimes(1);
    expect(body.locked).toBe(true);
    const elapsed = target === 'readiness' ? 8000 : target === 'tool' ? 9000 : 0;
    if (elapsed) {
      await jest.advanceTimersByTimeAsync(elapsed - 1);
      expect(settled).not.toHaveBeenCalled();
      await jest.advanceTimersByTimeAsync(1);
    } else if (target === 'caller') caller.abort(new Error('private-caller-detail'));
    else fetchTimeout.abort();
    await completion;
    await jest.advanceTimersByTimeAsync(0);
    expect(cancel).toHaveBeenCalledTimes(1);
    expect(body.locked).toBe(false);
    if (outcome === 'resolves') resolvePull();
    if (outcome === 'rejects') rejectPull(new Error('private-late-read-detail'));
    await jest.advanceTimersByTimeAsync(0);
    expect(settled).toHaveBeenCalledTimes(1);
    if (readiness) expect(readiness.response.status).toHaveBeenCalledWith(503);
    else expect(settled).toHaveBeenCalledWith(expect.objectContaining({ isError: true }));
    expect(pull).toHaveBeenCalledTimes(1);
    expect(cancel).toHaveBeenCalledTimes(1);
    if (outcome === 'rejects') expectErrorEnvelope(readiness?.response.json.mock.calls[0][0].correlationId ?? correlationId,
      'RESPONSE_CANCEL_FAILED', 'Backend response cancellation failed');
    expect(mockSendMessages).toHaveBeenCalledTimes(outcome === 'rejects' ? 2 : 1);
    expect(JSON.stringify([settled.mock.calls, readiness?.response.json.mock.calls, logSpy.mock.calls, mockSendMessages.mock.calls])).not.toContain('private-');
    expect(jest.getTimerCount()).toBe(0);
  });

  it('releases an errored stream reader and sanitizes the read failure', async () => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    const cancel = jest.fn();
    const body = new ReadableStream<Uint8Array>({
      pull() { throw new Error('private-read-detail'); },
      cancel,
    }, { highWaterMark: 0 });
    mockFetch.mockResolvedValue(new globalThis.Response(body));
    const statusTool = loadStatusTool();
    const correlationId = '11111111-1111-4111-8111-111111111111';
    const result = await statusTool({ correlationId });
    await jest.advanceTimersByTimeAsync(0);
    expect(result).toEqual(expect.objectContaining({ isError: true }));
    expect(body.locked).toBe(false);
    expect(cancel).not.toHaveBeenCalled();
    expectErrorEnvelope(correlationId, 'CONTROLPLANE_GETSTATUS_FAILED', 'controlPlane.getStatus failed: Monitoring backend unavailable');
    expect(mockSendMessages).toHaveBeenCalledTimes(1);
    expect(JSON.stringify([result, logSpy.mock.calls, mockSendMessages.mock.calls])).not.toContain('private-');
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each(['token', 'fetch'])('SDK cancellation prevents late %s completion from advancing the read', async (stage) => {
    let resolvePending!: (value: unknown) => void;
    const pending = new Promise(resolve => { resolvePending = resolve; });
    if (stage === 'token') mockGetToken.mockReturnValue(pending);
    else mockFetch.mockReturnValue(pending);
    const caller = new AbortController();
    const statusTool = loadStatusTool();
    const completion = statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' }, { signal: caller.signal });
    await jest.advanceTimersByTimeAsync(0);
    caller.abort();
    expect(await completion).toEqual(expect.objectContaining({ isError: true }));
    const cancel = jest.fn();
    const body = new ReadableStream<Uint8Array>({ cancel }, { highWaterMark: 0 });
    const getReader = jest.spyOn(body, 'getReader');
    resolvePending(stage === 'token' ? { token: 'test-only-token' } : new globalThis.Response(body));
    await jest.advanceTimersByTimeAsync(0);
    if (stage === 'token') expect(mockFetch).not.toHaveBeenCalled();
    expect(getReader).not.toHaveBeenCalled();
    expect(cancel).toHaveBeenCalledTimes(stage === 'fetch' ? 1 : 0);
    expect(body.locked).toBe(false);
    expect(jest.getTimerCount()).toBe(0);
  });

  it.each(['token', 'fetch', 'body'])('SDK extra.signal promptly cancels a hanging %s operation', async (stage) => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    const caller = new AbortController();
    const pending = new Promise<never>(() => undefined);
    const cancel = jest.fn();
    if (stage === 'token') mockGetToken.mockReturnValue(pending);
    if (stage === 'fetch') mockFetch.mockReturnValue(pending);
    if (stage === 'body') mockFetch.mockResolvedValue(new globalThis.Response(new ReadableStream({ cancel })));
    const statusTool = loadStatusTool();
    const completion = statusTool({ correlationId: '11111111-1111-4111-8111-111111111111' }, { signal: caller.signal });
    await jest.advanceTimersByTimeAsync(0);
    caller.abort(new Error('private-caller-detail'));
    const result = await completion;
    expect(result).toEqual(expect.objectContaining({ isError: true }));
    await jest.advanceTimersByTimeAsync(0);
    expect(JSON.stringify([result, logSpy.mock.calls, mockSendMessages.mock.calls])).not.toContain('private-caller-detail');
    expectErrorEnvelope('11111111-1111-4111-8111-111111111111', 'CONTROLPLANE_GETSTATUS_FAILED', 'controlPlane.getStatus failed: Monitoring backend unavailable');
    expect(mockSendMessages).toHaveBeenCalledTimes(1);
    expect(mockClose).toHaveBeenCalledTimes(1);
    expect(mockGetToken.mock.calls[0][1].abortSignal.aborted).toBe(true);
    if (stage !== 'token') expect(mockFetch.mock.calls[0][1].signal.aborted).toBe(true);
    if (stage === 'body') expect(cancel).toHaveBeenCalledTimes(1);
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
    }), { abortSignal: expect.any(AbortSignal) });
    await jest.advanceTimersByTimeAsync(5000);
  });

  it.each(['resolve', 'reject', 'abort-aware'])(
    'aborts a stalled publish and closes once independently of late send %s', async (outcome) => {
      process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
      mockGetToken.mockRejectedValue(new Error('private-token-detail'));
      let resolveSend!: () => void;
      let rejectSend!: (error: Error) => void;
      mockSendMessages.mockImplementation((_message: unknown, options: { abortSignal: AbortSignal }) =>
        new Promise<void>((resolve, reject) => {
          resolveSend = resolve;
          rejectSend = reject;
          if (outcome === 'abort-aware') options.abortSignal.addEventListener('abort', () => reject(new Error('private-send-detail')), { once: true });
        }),
      );
      const statusTool = loadStatusTool();
      const correlationId = '11111111-1111-4111-8111-111111111111';
      expect(await statusTool({ correlationId })).toEqual(expect.objectContaining({ isError: true }));
      const signal = mockSendMessages.mock.calls[0][1].abortSignal;
      await jest.advanceTimersByTimeAsync(4999);
      expect(signal.aborted).toBe(false);
      expect(mockClose).not.toHaveBeenCalled();
      await jest.advanceTimersByTimeAsync(1);
      expect(signal.aborted).toBe(true);
      expect(mockClose).toHaveBeenCalledTimes(1);
      const publishLog = logSpy.mock.calls.map(([line]) => JSON.parse(String(line)))
        .filter(entry => entry.message === 'Error routing publish unconfirmed');
      expect(publishLog).toEqual([expect.objectContaining({ correlationId, data: { errorCode: 'CONTROLPLANE_GETSTATUS_FAILED' } })]);
      const logCount = logSpy.mock.calls.length;
      if (outcome === 'resolve') resolveSend();
      if (outcome === 'reject') rejectSend(new Error('private-late-detail'));
      await jest.advanceTimersByTimeAsync(1000);
      expect(mockClose).toHaveBeenCalledTimes(1);
      expect(mockSendMessages).toHaveBeenCalledTimes(1);
      expect(logSpy.mock.calls).toHaveLength(logCount);
      expect(JSON.stringify(logSpy.mock.calls)).not.toContain('private-');
      expect(jest.getTimerCount()).toBe(0);
    },
  );

  it.each(['stalls', 'rejects', 'throws'])('bounds and sanitizes cleanup that %s after a stalled send', async (outcome) => {
    process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'servicebus.invalid';
    mockGetToken.mockRejectedValue(new Error('private-token-detail'));
    mockSendMessages.mockReturnValue(new Promise<never>(() => undefined));
    if (outcome === 'stalls') mockClose.mockReturnValue(new Promise<never>(() => undefined));
    if (outcome === 'rejects') mockClose.mockRejectedValue(new Error('private-close-detail'));
    if (outcome === 'throws') mockClose.mockImplementation(() => { throw new Error('private-close-detail'); });
    const statusTool = loadStatusTool();
    const correlationId = '11111111-1111-4111-8111-111111111111';
    expect(await statusTool({ correlationId })).toEqual(expect.objectContaining({ isError: true }));
    await jest.advanceTimersByTimeAsync(5000);
    expect(mockSendMessages.mock.calls[0][1].abortSignal.aborted).toBe(true);
    expect(mockClose).toHaveBeenCalledTimes(1);
    if (outcome === 'stalls') {
      await jest.advanceTimersByTimeAsync(999);
      expect(logSpy).not.toHaveBeenCalledWith(expect.stringContaining('sender cleanup unconfirmed'));
      await jest.advanceTimersByTimeAsync(1);
    }
    expect(logSpy.mock.calls.map(([line]) => JSON.parse(String(line))))
      .toContainEqual(expect.objectContaining({ correlationId, message: 'Error routing sender cleanup unconfirmed' }));
    expect(JSON.stringify(logSpy.mock.calls)).not.toContain('private-');
    expect(jest.getTimerCount()).toBe(0);
  });
});