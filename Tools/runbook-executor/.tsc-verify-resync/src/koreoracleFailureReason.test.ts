import { sanitizedRunbookReason } from './runbookDiagnostic';

describe('KoreOracle runbook failure diagnostics', () => {
  it('returns only the bounded structured reason', () => {
    const reason = sanitizedRunbookReason(JSON.stringify({
      reason: 'Graph GET applications failed\nHTTP 403',
      token: 'must-not-appear',
      environment: { SECRET: 'must-not-appear' },
    }));

    expect(reason).toBe('Graph GET applications failed HTTP 403');
    expect(reason).not.toContain('token');
    expect(reason).not.toContain('SECRET');
  });

  it('rejects unstructured and missing diagnostics', () => {
    expect(sanitizedRunbookReason('Bearer secret-value')).toBe('diagnostic-unavailable');
    expect(sanitizedRunbookReason(JSON.stringify({ status: 'FAILED' }))).toBe(
      'diagnostic-unavailable'
    );
  });

  it('bounds oversized reasons', () => {
    expect(sanitizedRunbookReason(JSON.stringify({ reason: 'x'.repeat(700) }))).toHaveLength(500);
  });
});
