import { z } from 'zod';
import { runbookExecuteInputSchema } from './runbookExecuteSchema';

const schema = z.object(runbookExecuteInputSchema);

describe('runbooks_execute input schema', () => {
  const baseInput = {
    runbookId: 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
    parameters: { image: 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:' + 'a'.repeat(64) },
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
    correlationId: 'f20ca8de-2d7f-473e-9576-98a89df69f08',
    severity: 'HIGH' as const,
  };

  it('rejects every invocation that omits approvalEnvelope', () => {
    expect(schema.safeParse(baseInput)).toMatchObject({ success: false });
  });

  it('accepts a complete context-bound approval envelope', () => {
    expect(schema.safeParse({
      ...baseInput,
      approvalEnvelope: {
        version: 1,
        algorithm: 'RS256',
        authorityId: 'governed-authority',
        authorityRole: 'deployment-approver',
        sourceChannel: 'registered-approval-channel',
        runbookId: baseInput.runbookId,
        correlationId: baseInput.correlationId,
        parametersSha256: 'b'.repeat(64),
        nonce: 'abcdefghijklmnop',
        issuedAt: '2026-07-11T12:00:00.000Z',
        expiresAt: '2026-07-11T12:05:00.000Z',
        signature: 'signature',
      },
    })).toMatchObject({ success: true });
  });

  it('keeps checkerApprovalEnvelope so dual-approval runbooks can be verified', () => {
    const envelope = {
      version: 1 as const, algorithm: 'RS256' as const, authorityId: 'checker', authorityRole: 'treasury-checker',
      sourceChannel: 'registered-approval-channel', runbookId: baseInput.runbookId,
      correlationId: baseInput.correlationId, parametersSha256: 'b'.repeat(64), nonce: 'n'.repeat(24),
      issuedAt: '2026-11-22T20:00:00Z', expiresAt: '2026-11-22T20:05:00Z', signature: 'sig',
    };
    const parsed = schema.safeParse({ ...baseInput, approvalEnvelope: { ...envelope, authorityId: 'maker' }, checkerApprovalEnvelope: envelope });
    expect(parsed.success).toBe(true);
    expect(parsed.success && parsed.data.checkerApprovalEnvelope?.authorityId).toBe('checker');
  });
});
