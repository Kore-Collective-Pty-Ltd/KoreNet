import { postTeamsAlert, requiresTeamsAlert } from './teamsAlert';

describe('Teams alert routing', () => {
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
    }, fetchImpl)).rejects.toThrow('HTTP 503');
  });
});