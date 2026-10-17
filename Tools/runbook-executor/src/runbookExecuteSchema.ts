import { z } from 'zod';

export const approvalEnvelopeSchema = z.object({
  version: z.literal(1),
  algorithm: z.literal('RS256'),
  authorityId: z.string().min(1),
  authorityRole: z.string().min(1),
  sourceChannel: z.string().min(1),
  runbookId: z.string().min(1),
  correlationId: z.string().uuid(),
  parametersSha256: z.string().regex(/^[a-f0-9]{64}$/),
  nonce: z.string().regex(/^[A-Za-z0-9_-]{16,128}$/),
  issuedAt: z.string().datetime({ offset: true }),
  expiresAt: z.string().datetime({ offset: true }),
  signature: z.string().min(1),
});

export const runbookExecuteInputSchema = {
  runbookId: z.string().describe('Runbook identifier (e.g. RB-SETTLEMENT-RETRY-001)'),
  parameters: z.object({}).passthrough().describe('Runbook-specific parameters — arbitrary JSON object'),
  confirmationPhrase: z
    .string()
    .describe('Must be exactly: "CONFIRM RUNBOOK EXECUTION: <runbookId>"'),
  correlationId: z.string().uuid().optional().describe('Correlation ID for tracing'),
  severity: z.enum(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']).default('HIGH'),
  approvalEnvelope: approvalEnvelopeSchema.describe(
    'Required short-lived, context-bound RS256 approval from the trusted authority registry',
  ),
  checkerApprovalEnvelope: approvalEnvelopeSchema.optional().describe(
    'Second RS256 approval from a distinct trusted authority — REQUIRED when the runbook spec declares contract.dualApprovalRequired: true; bound to the same runbookId, correlationId and parametersSha256 as the maker envelope',
  ),
};