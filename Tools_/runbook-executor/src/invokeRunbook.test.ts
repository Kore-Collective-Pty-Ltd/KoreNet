import { formatErrorReport, throwIfRunbookToolError } from './invokeRunbook';

describe('throwIfRunbookToolError', () => {
  it('turns MCP isError tool results into visible errors with inner details', () => {
    const serverPayload = {
      status: 'FAILED',
      runbookId: 'RB-PNR-GOLIVE-ARM-20260612',
      correlationId: 'corr-1',
      severity: 'CRITICAL',
      message: 'PNR arming failed',
      error: {
        name: 'Error',
        message: 'PNR arming failed',
        innerExceptionChain: ['HTTP 401 from /api/v1/pnr/go-live/arm', 'sentinel.admin token rejected'],
      },
    };

    let thrown: unknown;
    try {
      throwIfRunbookToolError({
        isError: true,
        content: [{ type: 'text', text: JSON.stringify(serverPayload) }],
      });
    } catch (error: unknown) {
      thrown = error;
    }

    expect(thrown).toBeInstanceOf(Error);
    const report = JSON.parse(formatErrorReport(thrown));
    expect(report.status).toBe('ERROR');
    expect(report.error.name).toBe('RunbookToolError');
    expect(report.error.message).toBe('PNR arming failed');
    expect(report.error.code).toBe('RUNBOOK_TOOL_ERROR');
    expect(report.error.body).toContain('HTTP 401 from /api/v1/pnr/go-live/arm');
    expect(report.innerExceptionChain[0].message).toBe('PNR arming failed');
    expect(report.innerExceptionChain[0].body).toContain('sentinel.admin token rejected');
  });

  it('does nothing for successful tool results', () => {
    expect(() =>
      throwIfRunbookToolError({
        content: [{ type: 'text', text: JSON.stringify({ status: 'COMPLETED' }) }],
      })
    ).not.toThrow();
  });

  it('preserves server-side script diagnostics for failed dispatches', () => {
    const serverPayload = {
      status: 'FAILED',
      runbookId: 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
      correlationId: 'corr-rollout-1',
      severity: 'HIGH',
      message: '[RUNBOOK] RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03 failed (exit 2). Detail: Missing required parameter: image. Review kubectl rollout state.',
      scriptDiagnostics: {
        status: 'FAILED',
        exitCode: 2,
        stdoutTail: '',
        stderrTail: 'Missing required parameter: image',
      },
      error: {
        name: 'RunbookDispatchError',
        message: '[RUNBOOK] RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03 failed (exit 2). Detail: Missing required parameter: image. Review kubectl rollout state.',
        innerExceptionChain: ['Missing required parameter: image'],
        scriptDiagnostics: {
          status: 'FAILED',
          exitCode: 2,
          stdoutTail: '',
          stderrTail: 'Missing required parameter: image',
        },
        guidance: 'Review kubectl rollout state.',
      },
    };

    let thrown: unknown;
    try {
      throwIfRunbookToolError({
        isError: true,
        content: [{ type: 'text', text: JSON.stringify(serverPayload) }],
      });
    } catch (error: unknown) {
      thrown = error;
    }

    expect(thrown).toBeInstanceOf(Error);
    const report = JSON.parse(formatErrorReport(thrown));
    expect(report.error.message).toContain('Missing required parameter: image');
    expect(report.error.body).toContain('scriptDiagnostics');
    expect(report.error.body).toContain('stderrTail');
    expect(report.error.body).toContain('Missing required parameter: image');
  });
});