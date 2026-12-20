import { postTeamsAlert, requiresTeamsAlert } from './teamsAlert';

describe('Teams alert routing', () => {
  test('bounds stalled delivery even if the transport ignores cancellation', async () => {
    jest.useFakeTimers();
    try {
      const fetchImpl = jest.fn().mockImplementation(() => new Promise<Response>(() => {}));
      const delivery = postTeamsAlert('https://example.invalid/private?sig=hidden', {
        correlationId: 'timeout-correlation', severity: 'HIGH',
        topic: 'korenet-infrastructure-errors', event: 'FAILED',
      }, fetchImpl, { attempts: 1, timeoutMs: 10_000 });
      const assertion = expect(delivery).rejects.toThrow(
        'Teams webhook transport failed; destinationHost=example.invalid; correlationId=timeout-correlation; delivery outcome unknown'
      );
      await jest.advanceTimersByTimeAsync(10_000);
      await assertion;
      expect(fetchImpl).toHaveBeenCalledTimes(1);
      expect(fetchImpl.mock.calls[0][1].signal.aborted).toBe(true);
      expect(jest.getTimerCount()).toBe(0);
    } finally {
      jest.useRealTimers();
    }
  });

  test('clears its deadline after successful delivery', async () => {
    jest.useFakeTimers();
    try {
      const fetchImpl = jest.fn().mockResolvedValue({ ok: true, status: 202 });
      await postTeamsAlert('https://example.invalid/teams', {
        correlationId: 'success-correlation', severity: 'HIGH', topic: 'topic', event: 'COMPLETED',
      }, fetchImpl);
      expect(jest.getTimerCount()).toBe(0);
      expect(fetchImpl.mock.calls[0][1].signal.aborted).toBe(false);
    } finally {
      jest.useRealTimers();
    }
  });

  test.each([
    ['RB-UMA-SPLIT-BRAIN-CONVERGE-001', 'HIGH'],
    ['RB-KRN-SPLIT-BRAIN-CONVERGE-001', 'CRITICAL'],
  ] as const)('routes convergence outcomes for %s', async (runbookId, severity) => {
    const fetchImpl = jest.fn().mockResolvedValue({ ok: true, status: 200 });
    for (const status of ['COMPLETED', 'FAILED']) {
      const event = `RUNBOOK_EXECUTION_${status}`;
      expect(requiresTeamsAlert(severity, event)).toBe(true);
      await postTeamsAlert('https://example.invalid/teams', {
        correlationId: 'convergence-correlation',
        severity,
        topic: 'korenet-infrastructure-errors',
        event,
        runbookId,
        status,
      }, fetchImpl);
    }
    expect(fetchImpl).toHaveBeenCalledTimes(2);
    for (const [index, status] of ['COMPLETED', 'FAILED'].entries()) {
      const body = JSON.parse(fetchImpl.mock.calls[index][1].body as string);
      expect(body.text).toContain(`Runbook: ${runbookId}`);
      expect(body.text).toContain(`Status: ${status}`);
      expect(body.text).toContain('CorrelationId: convergence-correlation');
      expect(body.text).toContain('Topic: korenet-infrastructure-errors');
      expect(body.text).not.toMatch(/expectedSnapshot|recoveryImage|signature/);
    }
  });

  test('routes HIGH/CRITICAL events and every error outcome', () => {
    expect(requiresTeamsAlert('LOW', 'RUNBOOK_AUDIT')).toBe(false);
    expect(requiresTeamsAlert('MEDIUM', 'RUNBOOK_AUDIT')).toBe(false);
    expect(requiresTeamsAlert('HIGH', 'RUNBOOK_AUDIT')).toBe(true);
    expect(requiresTeamsAlert('CRITICAL', 'RUNBOOK_AUDIT')).toBe(true);
    expect(requiresTeamsAlert('LOW', 'RUNBOOK_EXECUTION_FAILED')).toBe(true);
    expect(requiresTeamsAlert('MEDIUM', 'RUNBOOK_EXECUTION_REJECTED')).toBe(true);
    expect(requiresTeamsAlert('LOW', 'AUTH_ERROR')).toBe(true);
  });

  test('posts a bounded operational summary without event context data', async () => {
    const fetchImpl = jest.fn().mockResolvedValue({ ok: true, status: 200 });
    await postTeamsAlert(
      'https://example.invalid/teams',
      {
        correlationId: 'corr-123',
        severity: 'CRITICAL',
        topic: 'korenet-infrastructure-errors',
        event: 'RUNBOOK_EXECUTION_FAILED',
        runbookId: 'RB-TEST-001',
        status: 'FAILED',
      },
      fetchImpl
    );

    expect(fetchImpl).toHaveBeenCalledTimes(1);
    const body = JSON.parse(fetchImpl.mock.calls[0][1].body as string);
    expect(body.text).toContain('CorrelationId: corr-123');
    expect(body.text).toContain('Runbook: RB-TEST-001');
    expect(body.text).not.toContain('parameters');
  });

  test('fails closed when the webhook is missing or rejects the request', async () => {
    await expect(postTeamsAlert('', {
      correlationId: 'corr-123', severity: 'HIGH', topic: 'topic', event: 'FAILED',
    })).rejects.toThrow('TEAMS_WEBHOOK_URL is required');

    const fetchImpl = jest.fn().mockResolvedValue({ ok: false, status: 503 });
    await expect(postTeamsAlert('https://example.invalid/teams', {
      correlationId: 'corr-123', severity: 'HIGH', topic: 'topic', event: 'FAILED',
    }, fetchImpl, { retryDelayMs: 0 })).rejects.toThrow('HTTP 503');
    expect(fetchImpl).toHaveBeenCalledTimes(3);
  });

  test('reports the hostname and correlation without token-bearing URL components', async () => {
    const fetchImpl = jest.fn().mockResolvedValue({ ok: false, status: 503 });
    const call = postTeamsAlert('https://test-user:test-password@example.invalid/private-path?sig=test-token#test-fragment', {
      correlationId: 'corr-123', severity: 'HIGH', topic: 'topic', event: 'FAILED',
    }, fetchImpl, { retryDelayMs: 0 });
    await expect(call).rejects.toThrow('HTTP 503; destinationHost=example.invalid; correlationId=corr-123');
    await expect(call).rejects.not.toThrow(/test-user|test-password|private-path|test-token|test-fragment/);
    expect(fetchImpl).toHaveBeenCalledTimes(3);
  });

  test('redacts transport errors and their causes', async () => {
    const fetchImpl = jest.fn().mockRejectedValue(new Error('secret-url-token', {
      cause: new Error('secret-cause-token'),
    }));
    const call = postTeamsAlert('https://example.invalid/private-path?sig=test-token', {
      correlationId: 'corr-123', severity: 'HIGH', topic: 'topic', event: 'FAILED',
    }, fetchImpl, { retryDelayMs: 0 });
    await expect(call).rejects.toThrow('destinationHost=example.invalid; correlationId=corr-123; delivery outcome unknown');
    await expect(call).rejects.not.toHaveProperty('cause');
    await expect(call).rejects.not.toThrow(/secret-url-token|secret-cause-token|private-path|test-token/);
    expect(fetchImpl).toHaveBeenCalledTimes(3);
  });

  test('retries transient transport failures and succeeds', async () => {
    const fetchImpl = jest.fn()
      .mockRejectedValueOnce(new Error('socket hangup'))
      .mockResolvedValueOnce({ ok: true, status: 202 });
    await postTeamsAlert('https://example.invalid/teams', {
      correlationId: 'corr-retry', severity: 'HIGH', topic: 'topic', event: 'FAILED',
    }, fetchImpl, { retryDelayMs: 0 });
    expect(fetchImpl).toHaveBeenCalledTimes(2);
  });

  test('does not retry permanent client errors', async () => {
    const fetchImpl = jest.fn().mockResolvedValue({ ok: false, status: 400 });
    await expect(postTeamsAlert('https://example.invalid/teams', {
      correlationId: 'corr-400', severity: 'HIGH', topic: 'topic', event: 'FAILED',
    }, fetchImpl, { retryDelayMs: 0 })).rejects.toThrow('HTTP 400');
    expect(fetchImpl).toHaveBeenCalledTimes(1);
  });

  test('malformed URL is redacted before network access', async () => {
    const fetchImpl = jest.fn();
    const call = postTeamsAlert('not-a-url-with-private-token', {
      correlationId: 'corr-123', severity: 'HIGH', topic: 'topic', event: 'FAILED',
    }, fetchImpl);
    await expect(call).rejects.toThrow('TEAMS_WEBHOOK_URL is malformed; URL redacted');
    await expect(call).rejects.not.toThrow('private-token');
    expect(fetchImpl).not.toHaveBeenCalled();
  });
});
