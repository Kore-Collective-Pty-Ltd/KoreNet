import {
  checkPnrPreflight,
  evaluatePreflightResponse,
  loadPreflightConfigFromEnv,
} from './pnrPreflight';

describe('evaluatePreflightResponse', () => {
  it('allows when state Armed and killSwitchArmed false (camelCase)', () => {
    const d = evaluatePreflightResponse({
      state: 'Armed',
      killSwitchArmed: false,
      authoritativeTopics: [],
    });
    expect(d.allowed).toBe(true);
  });

  it('allows when state Armed and killSwitchArmed false (PascalCase)', () => {
    const d = evaluatePreflightResponse({
      State: 'Armed',
      KillSwitchArmed: false,
    });
    expect(d.allowed).toBe(true);
  });

  it('allows when System.Text.Json serializes Armed enum as numeric value', () => {
    const d = evaluatePreflightResponse({
      state: 1,
      killSwitchArmed: false,
    });
    expect(d.allowed).toBe(true);
  });

  it('refuses when System.Text.Json serializes NotArmed enum as numeric value', () => {
    const d = evaluatePreflightResponse({ state: 0, killSwitchArmed: false });
    expect(d.allowed).toBe(false);
    if (!d.allowed) expect(d.reason).toBe('PNR_GO_LIVE_NOT_ARMED');
  });

  it('refuses when System.Text.Json serializes Revoked enum as numeric value', () => {
    const d = evaluatePreflightResponse({ state: 2, killSwitchArmed: false });
    expect(d.allowed).toBe(false);
    if (!d.allowed) expect(d.reason).toBe('PNR_GO_LIVE_NOT_ARMED');
  });

  it('refuses when state is NotArmed', () => {
    const d = evaluatePreflightResponse({ state: 'NotArmed', killSwitchArmed: false });
    expect(d.allowed).toBe(false);
    if (!d.allowed) expect(d.reason).toBe('PNR_GO_LIVE_NOT_ARMED');
  });

  it('refuses when state is Revoked', () => {
    const d = evaluatePreflightResponse({ state: 'Revoked', killSwitchArmed: false });
    expect(d.allowed).toBe(false);
    if (!d.allowed) expect(d.reason).toBe('PNR_GO_LIVE_NOT_ARMED');
  });

  it('refuses when kill-switch armed even if state Armed', () => {
    const d = evaluatePreflightResponse({ state: 'Armed', killSwitchArmed: true });
    expect(d.allowed).toBe(false);
    if (!d.allowed) expect(d.reason).toBe('PNR_KILL_SWITCH_ARMED');
  });

  it('refuses when response is not an object', () => {
    const cases = [null, 'string', 42, []];
    for (const c of cases) {
      const d = evaluatePreflightResponse(c);
      expect(d.allowed).toBe(false);
      if (!d.allowed) expect(d.reason).toBe('PNR_PREFLIGHT_MALFORMED_RESPONSE');
    }
  });

  it('refuses when state field is missing', () => {
    const d = evaluatePreflightResponse({ killSwitchArmed: false });
    expect(d.allowed).toBe(false);
    if (!d.allowed) expect(d.reason).toBe('PNR_PREFLIGHT_MALFORMED_RESPONSE');
  });

  it('refuses when killSwitchArmed field is missing', () => {
    const d = evaluatePreflightResponse({ state: 'Armed' });
    expect(d.allowed).toBe(false);
    if (!d.allowed) expect(d.reason).toBe('PNR_PREFLIGHT_MALFORMED_RESPONSE');
  });

  it('refuses when killSwitchArmed is a non-boolean value', () => {
    const d = evaluatePreflightResponse({ state: 'Armed', killSwitchArmed: 'no' });
    expect(d.allowed).toBe(false);
    if (!d.allowed) expect(d.reason).toBe('PNR_PREFLIGHT_MALFORMED_RESPONSE');
  });
});

describe('loadPreflightConfigFromEnv', () => {
  it('reads PNR_PREFLIGHT_URL and PNR_PREFLIGHT_TOKEN', () => {
    const cfg = loadPreflightConfigFromEnv({
      PNR_PREFLIGHT_URL: 'https://pnr.internal/',
      PNR_PREFLIGHT_TOKEN: 'tk',
    } as NodeJS.ProcessEnv);
    expect(cfg.pnrPreflightUrl).toBe('https://pnr.internal/');
    expect(cfg.pnrPreflightToken).toBe('tk');
    expect(cfg.pnrPreflightDisabled).toBe(false);
  });

  it('respects PNR_PREFLIGHT_DISABLED=true', () => {
    expect(
      loadPreflightConfigFromEnv({ PNR_PREFLIGHT_DISABLED: 'true' } as NodeJS.ProcessEnv)
        .pnrPreflightDisabled
    ).toBe(true);
  });

  it('treats any value other than "true" as disabled=false (fail-closed)', () => {
    for (const v of ['false', '1', 'yes', '']) {
      expect(
        loadPreflightConfigFromEnv({ PNR_PREFLIGHT_DISABLED: v } as NodeJS.ProcessEnv)
          .pnrPreflightDisabled
      ).toBe(false);
    }
  });

  it('parses PNR_PREFLIGHT_TIMEOUT_MS, clamps to >= 100', () => {
    expect(
      loadPreflightConfigFromEnv({ PNR_PREFLIGHT_TIMEOUT_MS: '50' } as NodeJS.ProcessEnv).timeoutMs
    ).toBe(100);
    expect(
      loadPreflightConfigFromEnv({ PNR_PREFLIGHT_TIMEOUT_MS: '5000' } as NodeJS.ProcessEnv)
        .timeoutMs
    ).toBe(5000);
  });
});

describe('checkPnrPreflight', () => {
  function fetchReturning(body: unknown, init: { ok?: boolean; status?: number } = {}): typeof fetch {
    const ok = init.ok ?? true;
    const status = init.status ?? 200;
    return (async () =>
      ({
        ok,
        status,
        json: async () => body,
      })) as unknown as typeof fetch;
  }

  it('returns allowed when PNR_PREFLIGHT_DISABLED=true even without URL', async () => {
    const d = await checkPnrPreflight({ pnrPreflightDisabled: true });
    expect(d.allowed).toBe(true);
  });

  it('refuses fail-closed when neither URL nor disabled set', async () => {
    const d = await checkPnrPreflight({});
    expect(d.allowed).toBe(false);
    if (!d.allowed) expect(d.reason).toBe('PNR_PREFLIGHT_DISABLED_BUT_UNSET');
  });

  it('allows when PNR returns Armed and killSwitch false', async () => {
    const d = await checkPnrPreflight({
      pnrPreflightUrl: 'https://pnr.internal',
      fetchImpl: fetchReturning({ state: 'Armed', killSwitchArmed: false }),
    });
    expect(d.allowed).toBe(true);
  });

  it('refuses when PNR returns kill-switch armed', async () => {
    const d = await checkPnrPreflight({
      pnrPreflightUrl: 'https://pnr.internal',
      fetchImpl: fetchReturning({ state: 'Armed', killSwitchArmed: true }),
    });
    expect(d.allowed).toBe(false);
    if (!d.allowed) expect(d.reason).toBe('PNR_KILL_SWITCH_ARMED');
  });

  it('refuses on HTTP non-2xx', async () => {
    const d = await checkPnrPreflight({
      pnrPreflightUrl: 'https://pnr.internal',
      fetchImpl: fetchReturning({}, { ok: false, status: 503 }),
    });
    expect(d.allowed).toBe(false);
    if (!d.allowed) expect(d.reason).toBe('PNR_PREFLIGHT_HTTP_ERROR');
  });

  it('refuses on fetch throwing', async () => {
    const failingFetch = (async () => {
      throw new Error('ECONNREFUSED');
    }) as unknown as typeof fetch;
    const d = await checkPnrPreflight({
      pnrPreflightUrl: 'https://pnr.internal',
      fetchImpl: failingFetch,
    });
    expect(d.allowed).toBe(false);
    if (!d.allowed) expect(d.reason).toBe('PNR_PREFLIGHT_NETWORK_ERROR');
  });

  it('refuses on non-JSON body', async () => {
    const fetchImpl = (async () =>
      ({
        ok: true,
        status: 200,
        json: async () => {
          throw new Error('Unexpected token');
        },
      })) as unknown as typeof fetch;
    const d = await checkPnrPreflight({ pnrPreflightUrl: 'https://pnr.internal', fetchImpl });
    expect(d.allowed).toBe(false);
    if (!d.allowed) expect(d.reason).toBe('PNR_PREFLIGHT_MALFORMED_RESPONSE');
  });

  it('strips trailing slash on URL and joins status path', async () => {
    let observedUrl: string | undefined;
    const fetchImpl = (async (input: unknown) => {
      observedUrl = typeof input === 'string' ? input : String(input);
      return {
        ok: true,
        status: 200,
        json: async () => ({ state: 'Armed', killSwitchArmed: false }),
      };
    }) as unknown as typeof fetch;
    await checkPnrPreflight({ pnrPreflightUrl: 'https://pnr.internal//', fetchImpl });
    expect(observedUrl).toBe('https://pnr.internal/api/v1/pnr/go-live/status');
  });

  it('preserves the absolute cluster DNS hostname and refuses unauthorized responses', async () => {
    const fetchImpl = jest.fn().mockResolvedValue({ ok: false, status: 401 });
    const decision = await checkPnrPreflight({
      pnrPreflightUrl: 'http://koreops-pnr.korenet.svc.cluster.local.:8080',
      fetchImpl,
    });
    expect(fetchImpl).toHaveBeenCalledWith(
      'http://koreops-pnr.korenet.svc.cluster.local.:8080/api/v1/pnr/go-live/status',
      expect.objectContaining({ method: 'GET', signal: expect.any(AbortSignal) }),
    );
    expect(decision.allowed).toBe(false);
    if (!decision.allowed) expect(decision.reason).toBe('PNR_PREFLIGHT_HTTP_ERROR');
  });

  it('sends Authorization header when token configured', async () => {
    let observedAuth: string | undefined;
    const fetchImpl = (async (_input: unknown, init: { headers?: Record<string, string> } = {}) => {
      observedAuth = init.headers?.['authorization'];
      return {
        ok: true,
        status: 200,
        json: async () => ({ state: 'Armed', killSwitchArmed: false }),
      };
    }) as unknown as typeof fetch;
    await checkPnrPreflight({
      pnrPreflightUrl: 'https://pnr.internal',
      pnrPreflightToken: 'super-secret',
      fetchImpl,
    });
    expect(observedAuth).toBe('Bearer super-secret');
  });
});
