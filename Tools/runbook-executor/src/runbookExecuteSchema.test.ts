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

  const makerEnvelope = {
    version: 1,
    algorithm: 'RS256' as const,
    authorityId: 'maker-authority',
    authorityRole: 'payment-approver',
    sourceChannel: 'registered-approval-channel',
    runbookId: baseInput.runbookId,
    correlationId: baseInput.correlationId,
    parametersSha256: 'b'.repeat(64),
    nonce: 'abcdefghijklmnop',
    issuedAt: '2026-07-11T12:00:00.000Z',
    expiresAt: '2026-07-11T12:05:00.000Z',
    signature: 'signature',
  };

  it('accepts an optional checkerApprovalEnvelope alongside the maker envelope', () => {
    expect(schema.safeParse({
      ...baseInput,
      approvalEnvelope: makerEnvelope,
      checkerApprovalEnvelope: { ...makerEnvelope, authorityId: 'checker-authority', nonce: 'qrstuvwxyzabcdef' },
    })).toMatchObject({ success: true });
  });

  it('rejects a malformed checkerApprovalEnvelope', () => {
    expect(schema.safeParse({
      ...baseInput,
      approvalEnvelope: makerEnvelope,
      checkerApprovalEnvelope: { authorityId: 'checker-authority' },
    })).toMatchObject({ success: false });
  });

  it('still accepts a maker-only request — checker is optional at schema level, required by spec', () => {
    expect(schema.safeParse({ ...baseInput, approvalEnvelope: makerEnvelope }))
      .toMatchObject({ success: true });
  });
});